"""OpenAI 兼容摘要器（M2；M5 调用级事件与重试分类，docs/DESIGN.md v1.15 §4.3）。

- 切片：句段累积约 3000 字符/片，句边界断开，片内每句保留 [HH:MM:SS]；
- map：片级并行（map_workers，默认 4），逐片 partial 落盘 summary/part_XXXX.json；
- reduce：六段式（概览/要点/脉络/细节/观点/行动），落盘前校验标题与顺序；
- 缓存键：partial = 片内容哈希 + map 模板哈希 + model + language + max_tokens；
  整篇 summary_key = transcript 哈希 + signature()（见 §4.1.1 规则 5）；
- 原子写：partial / summary.md / summary_key.json 均临时文件 + os.replace；
- 重试（v1.15）：网络错误 / 超时 / 5xx 指数退避（1s、2s、4s…，最多 max_retries 次）；
  429 尊重 Retry-After（秒数与 HTTP-date，封顶 60s；缺失/解析失败/已过期回退指数退避）；
  4xx 不重试；
- LLM 调用级事件（v1.15）：每次请求结束发一条（ok/retry/giveup），
  kind=map|reduce（reduce 的 slice 字段为 None），elapsed_s 为单次请求耗时、
  wait_s 为退避秒数；event_hook 的一切异常吞掉（旁路纪律 DR-M5-09）；
- 脱敏（v1.15，DR-M5-04）：错误文本只含状态码 + 错误类型 + 失败定位
  （「片 i/N」或「reduce 阶段」），一律不含响应体；api_key 只进 HTTP 头，
  不入任何产物与日志。

测试注入缝（v1.15，DR-M5-01）：transport（HTTP 层，返回
status_code/headers/json()/text）+ sleep_fn，重试循环留在生产代码；
chat_fn（prompt -> str）为无重试纯逻辑缝，不进重试循环、不发调用级事件。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from jinja2 import Environment, FileSystemLoader

from ..config import LLMConfig
from ..models import Segment

SECTIONS = ("概览", "要点", "脉络", "细节", "观点", "行动")
DEFAULT_SLICE_CHARS = 3000

#: Retry-After 尊重上限（秒，§4.3）
RETRY_AFTER_CAP = 60.0


def _default_prompts_dir() -> Path:
    """模板目录解析（§4.3，v1.8）：VIDEOSUMMARY_PROMPTS_DIR 环境变量
    → 包内 videosummary/prompts/（package data，importlib.resources）
    → 仓库根 prompts/（开发期回退副本）。"""
    if env := os.environ.get("VIDEOSUMMARY_PROMPTS_DIR"):
        return Path(env).expanduser()
    from importlib.resources import files

    package_prompts = files("videosummary") / "prompts"
    if (package_prompts / "map.md.j2").is_file():
        return Path(str(package_prompts))  # 源码树与常规安装态均为真实目录
    return Path(__file__).resolve().parents[3] / "prompts"


PROMPTS_DIR = _default_prompts_dir()

ChatFn = Callable[[str], str]
Transport = Callable[..., Any]
SleepFn = Callable[[float], None]


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _fmt_time(seconds: float) -> str:
    whole = max(0, int(seconds))  # 秒级向下截断（§4.4）
    return f"{whole // 3600:02d}:{(whole % 3600) // 60:02d}:{whole % 60:02d}"


def _atomic_write(path: Path, content: str) -> None:
    """临时文件 + os.replace，不留半写产物（与 audio.wav 同一纪律）。"""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _retry_after_seconds(value: str | None, fallback: float) -> float:
    """429 退避（v1.15，DR-M5-05）：Retry-After 支持秒数与 HTTP-date（RFC 9110），
    封顶 RETRY_AFTER_CAP；缺失/解析失败/时间已过期 → fallback（指数退避）。"""
    if not value:
        return fallback
    text = value.strip()
    if text.isdigit():
        return min(float(text), RETRY_AFTER_CAP)
    try:
        from email.utils import parsedate_to_datetime

        dt = parsedate_to_datetime(text)
        if dt is None:
            return fallback
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        wait = (dt - datetime.now(timezone.utc)).total_seconds()
    except Exception:
        return fallback
    return min(wait, RETRY_AFTER_CAP) if wait > 0 else fallback


def slice_segments(segments: list[Segment], max_chars: int = DEFAULT_SLICE_CHARS) -> list[list[Segment]]:
    """按纯文本字符数切片，句边界断开（§4.3 切片规则）。"""
    slices: list[list[Segment]] = []
    current: list[Segment] = []
    current_len = 0
    for seg in segments:
        text_len = len(seg.text.strip())
        if current and current_len + text_len > max_chars:
            slices.append(current)
            current, current_len = [], 0
        current.append(seg)
        current_len += text_len
    if current:
        slices.append(current)
    return slices


def slice_text(slice_: list[Segment]) -> str:
    """片内文本：每句一行，[HH:MM:SS] 时间戳开头。"""
    return "\n".join(f"[{_fmt_time(s.start)}] {s.text.strip()}" for s in slice_)


def validate_sections(markdown: str) -> bool:
    """校验六个二级标题齐全、顺序固定，且每段正文非空（空段须写“无”，DR-M2-04/CR-M2-03）。"""
    headings = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", markdown))
    named = [m for m in headings if m.group(1).strip() in SECTIONS]
    if [m.group(1).strip() for m in named] != list(SECTIONS):
        return False
    for i, match in enumerate(named):
        end = named[i + 1].start() if i + 1 < len(named) else len(markdown)
        if not markdown[match.end():end].strip():
            return False  # 空段未写“无”视为不完整
    return True


class _RetryableError(Exception):
    """网络错误 / 超时 / 429 / 5xx，可按退避策略重试。"""


def _httpx_timeout(read_timeout: float | None):
    """构造 httpx 超时对象（DR-M5-P1-03；P2-01 固定 30s 语义）。

    read = 传入值（随 attempt 递增的读超时）；connect/write/pool **固定 30s**——
    不随 base 收缩（timeout_seconds=1 的 fail-fast 只作用于 read），
    也不随 attempt 放大（慢生成窗口只给 read 阶段）。
    """
    import httpx  # 惰性导入：纯逻辑测试经 chat_fn/transport 注入，不强依赖 httpx

    t = float(read_timeout) if read_timeout is not None else 30.0
    return httpx.Timeout(connect=30.0, read=t, write=30.0, pool=30.0)


def _attempt_timeout(base: float, attempt: int) -> float:
    """第 n 次尝试的读超时：min(base × n, 2 × base)（v1.18 封顶，DR-M5-P1-02）。

    递增给慢 provider 更长的后续窗口（Gate A 实证 reduce 34.7s ~ >180s），
    封顶 2×base 保证最坏总等待 = (1 + 2×max_retries) × base + 指数退避秒数，
    不会随 n 无限放大（v1.17 无封顶时默认配置最坏 1200s/1800s）。
    """
    return min(base * attempt, base * 2)


class _HttpxTransport:
    """默认 transport：httpx 实现。契约（DR-M5-01）：超时统一转 builtin
    `TimeoutError`（事件分类 error_kind=timeout）；其余网络异常原样抛出
    （error_kind=transport）；返回对象需有 status_code/headers/json()/text。"""

    def __call__(self, method: str, url: str, *, headers=None, json=None, timeout=None):
        import httpx  # 惰性导入：纯逻辑测试经 chat_fn/transport 注入，不强依赖 httpx 安装

        try:
            return httpx.request(method, url, headers=headers, json=json,
                                 timeout=_httpx_timeout(timeout))
        except httpx.TimeoutException as exc:
            raise TimeoutError(str(exc)) from exc


class OpenAICompatSummarizer:
    def __init__(
        self,
        config: LLMConfig,
        *,
        language: str | None = None,
        slice_chars: int = DEFAULT_SLICE_CHARS,
        prompts_dir: Path = PROMPTS_DIR,
        chat_fn: ChatFn | None = None,
        event_hook: Callable[[dict], None] | None = None,
        transport: Transport | None = None,
        sleep_fn: SleepFn | None = None,
    ):
        self.config = config
        self.language = language
        self.slice_chars = slice_chars
        self.prompts_dir = Path(prompts_dir)
        self._chat_fn = chat_fn  # 无重试纯逻辑缝（DR-M5-01）；None 时走 transport 生产重试路径
        self.event_hook = event_hook  # pipeline 默认路径自动接线（DR-M5-08）
        self._transport: Transport = transport or _HttpxTransport()
        self._sleep: SleepFn = sleep_fn or time.sleep

    @property
    def is_configured(self) -> bool:
        return self.config.configured

    # ---- 签名与缓存键（§4.1.1 规则 5 / §4.3）----

    def _template_hash(self, name: str) -> str:
        return hashlib.sha256((self.prompts_dir / name).read_bytes()).hexdigest()[:16]

    def signature(self) -> dict:
        """summary_key 的摘要侧字段（v1.5，含 language）。"""
        return {
            "backend": "openai_compat",
            "model": self.config.model,
            "language": self.language or "auto",
            "slice_chars": self.slice_chars,
            "max_tokens": self.config.max_tokens,
            "map_template": self._template_hash("map.md.j2"),
            "reduce_template": self._template_hash("reduce.md.j2"),
        }

    def summary_key(self, transcript_hash: str) -> dict:
        return {"transcript_hash": transcript_hash, **self.signature()}

    def _partial_key(self, slice_: list[Segment]) -> dict:
        sig = self.signature()
        return {
            "slice_hash": _hash_text(slice_text(slice_)),
            "map_template": sig["map_template"],
            "model": sig["model"],
            "language": sig["language"],
            "max_tokens": sig["max_tokens"],
        }

    def summary_valid(self, work_dir: Path, segments: list[Segment]) -> bool:
        """resume 复用判定：summary.md 存在、六段完整、summary_key 一致。"""
        summary_md = Path(work_dir) / "summary.md"
        key_file = Path(work_dir) / "summary" / "summary_key.json"
        if not summary_md.is_file() or not key_file.is_file():
            return False
        try:
            if not validate_sections(summary_md.read_text(encoding="utf-8")):
                return False
            stored = json.loads(key_file.read_text(encoding="utf-8"))
        except Exception:
            return False  # 损坏一律视为失效（DR-M2-04）
        transcript_hash = _hash_text(json.dumps([s.to_dict() for s in segments], ensure_ascii=False))
        return stored == self.summary_key(transcript_hash)

    # ---- 主流程 ----

    def summarize(
        self, segments: list[Segment], work_dir: Path, *, title: str | None = None
    ) -> Path:
        if not self.is_configured:
            raise RuntimeError(
                "LLM 未配置：请在 ~/.videosummary/config.toml 填写 [llm] "
                "base_url / api_key / model，或用 VIDEOSUMMARY_LLM_* 环境变量"
            )
        work_dir = Path(work_dir)
        summary_dir = work_dir / "summary"
        summary_dir.mkdir(parents=True, exist_ok=True)

        slices = slice_segments(segments, self.slice_chars)
        partials = self._map(slices, summary_dir)
        markdown = self._reduce(partials, title=title or "")
        if not validate_sections(markdown):
            raise RuntimeError("reduce 结果未通过六段式完整性校验（缺标题或顺序错误），未落盘")

        out = work_dir / "summary.md"
        _atomic_write(out, markdown)
        transcript_hash = _hash_text(json.dumps([s.to_dict() for s in segments], ensure_ascii=False))
        _atomic_write(
            summary_dir / "summary_key.json",
            json.dumps(self.summary_key(transcript_hash), ensure_ascii=False, indent=2),
        )
        return out

    def _map(self, slices: list[list[Segment]], summary_dir: Path) -> list[str]:
        results: list[str | None] = [None] * len(slices)

        def work(index: int, slice_: list[Segment]) -> str:
            cache = summary_dir / f"part_{index:04d}.json"
            key = self._partial_key(slice_)
            if cache.is_file():
                try:
                    data = json.loads(cache.read_text(encoding="utf-8"))
                    if data.get("key") == key and isinstance(data.get("text"), str):
                        return data["text"]  # 缓存命中（mtime 不变）
                except Exception:
                    pass  # 半写/损坏 partial 视为 miss（DR-M2-04）
            prompt = self._render(
                "map.md.j2",
                chunk_text=slice_text(slice_),
                chunk_index=index + 1,
                chunk_count=len(slices),
            )
            if self._chat_fn is not None:
                text = self._chat_fn(prompt)  # 纯逻辑缝：无重试、无调用级事件
            else:
                text = self._call_llm(
                    prompt, kind="map", slice_index=index, slice_count=len(slices)
                )
            _atomic_write(cache, json.dumps({"key": key, "text": text}, ensure_ascii=False))
            return text

        workers = max(1, self.config.map_workers)
        pool = ThreadPoolExecutor(max_workers=workers)
        futures = {pool.submit(work, i, s): i for i, s in enumerate(slices)}
        try:
            for future in as_completed(futures):
                results[futures[future]] = future.result()  # 按片序回填，与完成顺序无关
        except BaseException:
            # 中断语义（§4.3 并发模型，CR-M2-02）：排队片取消；在飞片执行完并正常
            # 落盘（其 partial 有效，resume 可复用）；进程终止时才随进程作废
            pool.shutdown(wait=True, cancel_futures=True)
            raise
        else:
            pool.shutdown(wait=True)
        return [r or "" for r in results]

    def _reduce(self, partials: list[str], *, title: str) -> str:
        prompt = self._render("reduce.md.j2", title=title, partials="\n\n".join(partials))
        if self._chat_fn is not None:
            return self._chat_fn(prompt)
        return self._call_llm(prompt, kind="reduce")

    def _render(self, name: str, **variables) -> str:
        env = Environment(
            loader=FileSystemLoader(self.prompts_dir),
            autoescape=False,
            keep_trailing_newline=True,
        )
        return env.get_template(name).render(**variables)

    # ---- LLM 调用级事件（v1.15，DR-M5-08/09/11）----

    def _emit_llm(self, *, kind: str, attempt: int, result: str, elapsed_s: float,
                  slice_index: int | None = None, slice_count: int | None = None,
                  wait_s: float | None = None, error_kind: str | None = None,
                  raw_error: str | None = None) -> None:
        """每次 LLM 请求结束发一条事件；hook 的一切异常吞掉（旁路，DR-M5-09）。

        raw_error（AR-M5-01）：仅 giveup 时传入——底层 provider 异常原文只进
        事件 detail（终端/透出路径），持久化 error 字段保持收敛口径。
        """
        hook = self.event_hook
        if hook is None:
            return
        location = (
            f"片 {slice_index + 1}/{slice_count}" if kind == "map" else "reduce"
        )
        event: dict[str, Any] = {
            "kind": kind,
            "slice_index": slice_index,
            "slice_count": slice_count,
            "attempt": attempt,
            "result": result,
            "elapsed_s": round(elapsed_s, 3),
        }
        if wait_s is not None:
            event["wait_s"] = wait_s
        if error_kind is not None:
            event["error_kind"] = error_kind
        result_text = {"ok": "成功", "retry": "将重试", "giveup": "放弃"}[result]
        detail = f"LLM {kind}（{location}）第 {attempt} 次请求{result_text}（{elapsed_s:.1f}s）"
        if error_kind:
            detail += f"，错误类型 {error_kind}"
        if wait_s is not None:
            detail += f"，{wait_s:.0f}s 后重试"
        if raw_error:
            detail += f"：{raw_error}"
        event["detail"] = detail
        try:
            hook(event)
        except Exception:
            pass

    # ---- HTTP 调用（生产重试路径；fake transport 走同一循环，DR-M5-01）----

    def _call_llm(
        self,
        prompt: str,
        *,
        kind: str,
        slice_index: int | None = None,
        slice_count: int | None = None,
    ) -> str:
        location = (
            f"片 {slice_index + 1}/{slice_count}" if kind == "map" else "reduce 阶段"
        )
        last_error: Exception | None = None
        last_kind = "transport"
        for attempt in range(1, self.config.max_retries + 2):
            t0 = time.monotonic()
            try:
                resp = self._transport(
                    "POST",
                    f"{self.config.base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {self.config.api_key}"},
                    json={
                        "model": self.config.model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": self.config.max_tokens,
                    },
                    timeout=_attempt_timeout(self.config.timeout_seconds, attempt),  # v1.18：递增封顶 2×base
                )
            except Exception as exc:
                # transport 层异常：TimeoutError → timeout；其余 → transport（契约见 _HttpxTransport）
                elapsed = time.monotonic() - t0
                error_kind = "timeout" if isinstance(exc, TimeoutError) else "transport"
                last_error, last_kind = exc, error_kind
                if attempt <= self.config.max_retries:
                    wait = float(2 ** (attempt - 1))  # 指数退避：1s、2s、4s…
                    self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                                   attempt=attempt, result="retry", elapsed_s=elapsed,
                                   wait_s=wait, error_kind=error_kind)
                    self._sleep(wait)
                    continue
                self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                               attempt=attempt, result="giveup", elapsed_s=elapsed,
                               error_kind=error_kind, raw_error=str(last_error))
                break

            elapsed = time.monotonic() - t0
            if resp.status_code == 200:
                try:
                    choice = resp.json()["choices"][0]
                    content = choice.get("message", {}).get("content")
                except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                    # 200 但响应非法/缺字段（CR-M5-02）：请求已发生，必须留 giveup 事件
                    self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                                   attempt=attempt, result="giveup", elapsed_s=elapsed,
                                   error_kind="invalid_response")
                    raise RuntimeError(
                        f"LLM 响应解析失败（{location}，HTTP 200 但响应结构非法）"
                    ) from exc
                if not content:
                    # v1.17：空内容按可重试错误处理（Gate A 4a/4b 实证同参数重试大概率恢复）
                    reason = choice.get("finish_reason")
                    hint = (
                        "：输出预算被思考（reasoning）耗尽，请调大 [llm] max_tokens"
                        if reason == "length"
                        else ""
                    )
                    last_error = _RetryableError(f"空内容（finish_reason={reason}）{hint}")
                    last_kind = "empty_content"
                    if attempt <= self.config.max_retries:
                        wait = float(2 ** (attempt - 1))  # 与 5xx 同口径指数退避
                        self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                                       attempt=attempt, result="retry", elapsed_s=elapsed,
                                       wait_s=wait, error_kind="empty_content")
                        self._sleep(wait)
                        continue
                    self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                                   attempt=attempt, result="giveup", elapsed_s=elapsed,
                                   error_kind="empty_content", raw_error=str(last_error))
                    break
                self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                               attempt=attempt, result="ok", elapsed_s=elapsed)
                return content

            if resp.status_code in (429,) or resp.status_code >= 500:
                error_kind = "http_429" if resp.status_code == 429 else "http_5xx"
                last_error = _RetryableError(f"HTTP {resp.status_code}")
                last_kind = error_kind
                if attempt <= self.config.max_retries:
                    fallback = float(2 ** (attempt - 1))
                    wait = (
                        _retry_after_seconds(resp.headers.get("Retry-After"), fallback)
                        if resp.status_code == 429
                        else fallback
                    )
                    self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                                   attempt=attempt, result="retry", elapsed_s=elapsed,
                                   wait_s=wait, error_kind=error_kind)
                    self._sleep(wait)
                    continue
                self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                               attempt=attempt, result="giveup", elapsed_s=elapsed,
                               error_kind=error_kind, raw_error=str(last_error))
                break

            # 4xx：不重试；脱敏口径（DR-M5-04）——错误不含响应体
            self._emit_llm(kind=kind, slice_index=slice_index, slice_count=slice_count,
                           attempt=attempt, result="giveup", elapsed_s=elapsed,
                           error_kind="http_4xx")
            raise RuntimeError(f"LLM 请求失败（{location}，HTTP {resp.status_code}，不重试）")

        # AR-M5-01：持久化 error 只含类型/定位/次数（v1.17 口径）；底层原文已在
        # giveup 事件的 detail 透出（终端/事件路径）。
        raise RuntimeError(
            f"LLM 请求重试耗尽（{location}，{self.config.max_retries} 次，{last_kind}）"
        )
