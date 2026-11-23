"""M2 摘要自动化验收（docs/DESIGN.md v1.6 §6.2A）：mock LLM + 双 fixture。

- M1 fixture 思路保留在 test_e2e_fixture.py（边界/续跑）；本文件聚焦摘要链路。
- M2 fixture（DR-M2-07/11 选项③/DR-M2-12）：LongMockASR 在各块信任区内产生
  120 句 × 约 110 字符的长 transcript，走完整 run_pipeline，按 3000 字/片 ≥4 片。
- mock 注入：Summarizer 经 run_pipeline(..., summarizer=...) 注入（DR-M2-05）；
  LLM 调用经 OpenAICompatSummarizer(chat_fn=...) 注入。全程禁止 monkeypatch。

无 ffmpeg/ffprobe 时跳过（与 M1 fixture 同一前提）。
"""

import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from videosummary.config import LLMConfig
from videosummary.deps import locate_tool
from videosummary.models import ChunkResult, Segment
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job
from videosummary.summarize.openai_compat import (
    PROMPTS_DIR,
    OpenAICompatSummarizer,
    validate_sections,
)

FFMPEG = locate_tool("ffmpeg")
FFPROBE = locate_tool("ffprobe")

DURATION = 1205.0  # 3 块：[0,600) [600,1200) [1200,1205]
SENTENCE_CHARS = 110
TOTAL_SENTENCES = 120  # 120×110=13200 字符 → 5 片（3000 字符/片）

SIX_SECTION_MD = """## 概览
测试概览。

## 要点
- 要点一

## 脉络
[00:00:10] 开场。

## 细节
术语：fixture。

## 观点
无

## 行动
无
"""

FAKE_CFG = LLMConfig(base_url="https://example.invalid/v1", api_key="sk-test1234", model="m1")


def _sentence(n: int) -> str:
    return (f"第{n:03d}句" + "内容" * 52)[:SENTENCE_CHARS]


def _long_segments(plan) -> list[Segment]:
    """各块信任区内的长句段（窗口相对时间）。共 60/50/10 句分布在三块。"""
    if plan.index == 0:
        pairs = [(10.0 * i, 10.0 * i + 8.0, _sentence(i)) for i in range(60)]
    elif plan.index == 1:
        pairs = [(600.0 + 10.0 * k, 600.0 + 10.0 * k + 8.0, _sentence(60 + k)) for k in range(50)]
    else:
        pairs = [(1200.2 + 0.45 * k, 1200.2 + 0.45 * k + 0.3, _sentence(110 + k)) for k in range(10)]
    return [Segment(start - plan.window_start, end - plan.window_start, text) for start, end, text in pairs]


class LongMockASR:
    """M2 fixture 的 mock ASR：按块返回信任区内的长句段（无缓存，成本为零）。"""

    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        results = []
        for plan, _path in chunks:
            segs = _long_segments(plan)
            results.append(ChunkResult(text="".join(s.text for s in segs), segments=segs))
        return results

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return False


class MockSummarizer:
    """pipeline 开关组合用的可控 mock（DR-M2-05 注入点）。"""

    is_configured = True

    def __init__(self):
        self.calls = 0

    def signature(self):
        return {"backend": "mock"}

    def summary_valid(self, work_dir, segments) -> bool:
        path = Path(work_dir) / "summary.md"
        return path.exists() and validate_sections(path.read_text(encoding="utf-8"))

    def summarize(self, segments, work_dir, *, title=None):
        self.calls += 1
        out = Path(work_dir) / "summary.md"
        out.write_text(SIX_SECTION_MD, encoding="utf-8")
        return out


class ChatRecorder:
    """chat_fn 工厂：区分 map/reduce 提示词，支持失败注入与并发观测。"""

    def __init__(self, fail_on_slice: int | None = None, slow: float = 0.0, reduce_md: str | None = None):
        self.fail_on_slice = fail_on_slice  # 片序号（1 起），map 该片时抛异常（立即，不经过 slow）
        self.slow = slow
        self.reduce_md = reduce_md
        self.map_prompts: list[str] = []
        self.reduce_prompts: list[str] = []
        self._lock = threading.Lock()
        self._inflight = 0
        self.max_inflight = 0

    def __call__(self, prompt: str) -> str:
        with self._lock:
            self._inflight += 1
            self.max_inflight = max(self.max_inflight, self._inflight)
        try:
            is_map = "六段式结构化摘要" not in prompt  # reduce 模板特征句
            if is_map and self.fail_on_slice and f"第 {self.fail_on_slice} /" in prompt:
                raise RuntimeError("simulated map failure")  # 立即失败，不占慢速窗口
            if self.slow:
                time.sleep(self.slow)
            if not is_map:
                self.reduce_prompts.append(prompt)
                return self.reduce_md or SIX_SECTION_MD
            self.map_prompts.append(prompt)
            slice_no = re.search(r"第 (\d+) /", prompt).group(1)  # 按片序号标记，非调用顺序
            return f"片纪要{slice_no}"
        finally:
            with self._lock:
                self._inflight -= 1


def _make_fixture(path: Path) -> None:
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={DURATION}",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(path),
        ],
        check=True,
    )


def _mtimes(directory: Path, pattern: str) -> dict[str, float]:
    return {p.name: p.stat().st_mtime for p in sorted(directory.glob(pattern))}


def _summarizer(chat: ChatRecorder, **overrides) -> OpenAICompatSummarizer:
    cfg = LLMConfig(
        base_url=overrides.pop("base_url", FAKE_CFG.base_url),
        api_key=FAKE_CFG.api_key,
        model=overrides.pop("model", FAKE_CFG.model),
        max_tokens=overrides.pop("max_tokens", FAKE_CFG.max_tokens),
        map_workers=overrides.pop("map_workers", FAKE_CFG.map_workers),
    )
    return OpenAICompatSummarizer(cfg, chat_fn=chat, **overrides)


@unittest.skipUnless(FFMPEG and FFPROBE, "需要 ffmpeg/ffprobe 可用")
class TestM2Summarize(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.media = tmp / "fixture.wav"
        _make_fixture(self.media)
        self.out = tmp / "out"

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, chat: ChatRecorder | None = None, summarizer=None, **summarizer_overrides):
        summarizer = summarizer or _summarizer(chat or ChatRecorder(), **summarizer_overrides)
        return run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                            summarizer=summarizer)

    # ---- 验收 A-1：六段式 ----
    def test_six_sections(self):
        self._run(ChatRecorder())
        md = (self.out / "summary.md").read_text(encoding="utf-8")
        self.assertTrue(validate_sections(md))
        for name in ("概览", "要点", "脉络", "细节", "观点", "行动"):
            self.assertIn(f"## {name}", md)
        self.assertIn("## 观点\n无", md)  # 空段保留标题写“无”
        # CR-M2-04：run.json 的 llm_model 取自实际摘要器签名，而非全局配置
        run_manifest = json.loads((self.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run_manifest["llm_model"], "m1")
        self.assertNotIn("sk-test1234", json.dumps(run_manifest))  # 密钥不落盘

    # ---- CR-M2-03：空段未写“无”视为不完整 ----
    def test_empty_section_rejected(self):
        bad_md = SIX_SECTION_MD.replace("## 观点\n无", "## 观点\n")  # 空正文
        self.assertFalse(validate_sections(bad_md))
        with self.assertRaises(RuntimeError):
            self._run(ChatRecorder(reduce_md=bad_md))
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "failed")
        self.assertFalse((self.out / "summary.md").exists())  # 校验不过不落盘

    # ---- CR-M2-02：并行失败时在飞片执行完并正常落盘，resume 复用 ----
    def test_parallel_failure_inflight_persist(self):
        chat1 = ChatRecorder(fail_on_slice=1, slow=0.05)  # 片 1 立即失败，其余在飞
        with self.assertRaises(RuntimeError):
            self._run(chat1, map_workers=4)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "failed")
        part1 = self.out / "summary" / "part_0001.json"  # 片 2（在飞片）应已正常落盘
        self.assertTrue(part1.exists())
        mtime1 = part1.stat().st_mtime

        chat2 = ChatRecorder()
        self._run(chat2, map_workers=4)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        self.assertEqual(part1.stat().st_mtime, mtime1)  # 在飞片 partial 被复用
        self.assertIn("第 1 /", "\n".join(chat2.map_prompts))  # 失败片重算
        self.assertNotIn("第 2 /", "\n".join(chat2.map_prompts))  # 在飞片不重算
        self.assertLessEqual(len(chat2.map_prompts), 2)  # 失败片 + 至多 1 个被取消的排队片

    # ---- 验收 A-2：模板渲染 ----
    def test_template_rendering(self):
        chat = ChatRecorder()
        self._run(chat)
        self.assertEqual(len(chat.map_prompts), 5)  # 13200 字符 → 5 片
        # map 默认 4 线程并行，map_prompts 记录顺序是线程唤醒序，不保证按片序；
        # 按提示词内嵌片序号排序后再断言（ChatRecorder 也靠该序号而非调用顺序标记）。
        ordered = sorted(chat.map_prompts, key=lambda p: int(re.search(r"第 (\d+) /", p).group(1)))
        self.assertIn("[00:00:10]", ordered[0])  # 片内每句带时间戳
        self.assertIn("第 1 / 5 片", ordered[0])
        self.assertIn("第 5 / 5 片", ordered[4])
        self.assertEqual(len(chat.reduce_prompts), 1)
        self.assertIn("fixture", chat.reduce_prompts[0])  # title（文件名 stem）
        self.assertIn("片纪要", chat.reduce_prompts[0])  # partials 汇入

    # ---- 验收 A-3：中断续跑（M2 fixture，DR-M2-12）----
    def test_interrupt_resume_partial_reuse(self):
        # map_workers=1 串行：片 1 成功落盘后片 2 抛异常，片 3-5 取消（不猜并发时序）
        chat1 = ChatRecorder(fail_on_slice=2)
        with self.assertRaises(RuntimeError):
            self._run(chat1, map_workers=1)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "failed")
        part0 = self.out / "summary" / "part_0000.json"
        self.assertTrue(part0.exists())
        mtime0 = part0.stat().st_mtime
        self.assertFalse((self.out / "summary" / "part_0001.json").exists())
        self.assertFalse((self.out / "summary.md").exists())

        chat2 = ChatRecorder()
        done_parts = {p.name for p in (self.out / "summary").glob("part_*.json")}
        self._run(chat2, map_workers=1)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        self.assertEqual(part0.stat().st_mtime, mtime0)  # 片 1 partial 复用
        # 只补缺失片（失败时已落盘的 partial 保留，数量按 resume 前的实际缓存计）
        self.assertEqual(len(chat2.map_prompts), 5 - len(done_parts))
        self.assertNotIn("第 1 /", "\n".join(chat2.map_prompts))
        self.assertTrue((self.out / "summary.md").exists())

    # ---- 验收 A-4：失效键逐项（DR-M2-09）----
    def test_invalidation_keys(self):
        chat = ChatRecorder()
        self._run(chat)
        parts0 = _mtimes(self.out / "summary", "part_*.json")
        summary0 = (self.out / "summary.md").stat().st_mtime
        time.sleep(0.02)

        # model 变化 → partial 全部重算 + summary 重算
        chat_m = ChatRecorder()
        self._run(chat_m, model="m2")
        self.assertEqual(len(chat_m.map_prompts), 5)
        for name, mtime in _mtimes(self.out / "summary", "part_*.json").items():
            self.assertNotEqual(mtime, parts0[name])
        parts1 = _mtimes(self.out / "summary", "part_*.json")
        time.sleep(0.02)

        # reduce 模板变化 → 仅 summary 重算，partial 复用（后续运行沿用 model=m2 与 prompts2）
        prompts2 = Path(self._tmp.name) / "prompts2"
        shutil.copytree(PROMPTS_DIR, prompts2)
        (prompts2 / "reduce.md.j2").write_text(
            (prompts2 / "reduce.md.j2").read_text(encoding="utf-8") + "\n<!-- v2 -->\n",
            encoding="utf-8",
        )
        chat_r = ChatRecorder()
        self._run(chat_r, model="m2", prompts_dir=prompts2)
        self.assertEqual(len(chat_r.map_prompts), 0)  # partial 全复用
        self.assertEqual(len(chat_r.reduce_prompts), 1)
        self.assertEqual(_mtimes(self.out / "summary", "part_*.json"), parts1)
        self.assertNotEqual((self.out / "summary.md").stat().st_mtime, summary0)

        # base_url 变化 → 全部复用（显式非失效键）
        chat_b = ChatRecorder()
        self._run(chat_b, model="m2", prompts_dir=prompts2, base_url="https://other.invalid/v2")
        self.assertEqual(len(chat_b.map_prompts) + len(chat_b.reduce_prompts), 0)

        # language 变化 → partial 全部重算
        chat_l = ChatRecorder()
        self._run(chat_l, model="m2", prompts_dir=prompts2, language="en")
        self.assertEqual(len(chat_l.map_prompts), 5)

        # max_tokens 变化 → partial 全部重算
        chat_t = ChatRecorder()
        self._run(chat_t, model="m2", prompts_dir=prompts2, language="en", max_tokens=8192)
        self.assertEqual(len(chat_t.map_prompts), 5)

    # ---- 验收 A-5：并发（M2 fixture，DR-M2-03/07）----
    def test_concurrency(self):
        chat = ChatRecorder(slow=0.05)
        self._run(chat, map_workers=4)
        self.assertGreaterEqual(chat.max_inflight, 2)
        self.assertLessEqual(chat.max_inflight, 4)
        # partials 按片序合并：reduce 提示词中片纪要序号升序
        reduce_prompt = chat.reduce_prompts[0]
        positions = [reduce_prompt.index(f"片纪要{i}") for i in range(1, 6)]
        self.assertEqual(positions, sorted(positions))

        out2 = Path(self._tmp.name) / "out2"
        chat1 = ChatRecorder(slow=0.05)
        run_pipeline(str(self.media), out2, asr_backend=LongMockASR(),
                     summarizer=_summarizer(chat1, map_workers=1))
        self.assertEqual(chat1.max_inflight, 1)  # map_workers=1 即串行

    # ---- 验收 A-6：原子性与完整性（DR-M2-04）----
    def test_atomicity_and_integrity(self):
        self._run(ChatRecorder())
        # 损坏 partial（且 summary 层失效）→ 该片视为 miss 重算，其余片复用
        (self.out / "summary" / "part_0000.json").write_text("{broken", encoding="utf-8")
        (self.out / "summary.md").unlink()
        (self.out / "summary" / "summary_key.json").unlink()
        chat = ChatRecorder()
        self._run(chat)
        self.assertEqual(len(chat.map_prompts), 1)
        self.assertIn("第 1 /", chat.map_prompts[0])
        self.assertEqual(len(chat.reduce_prompts), 1)
        # 缺标题的 summary.md → 完整性失效，重算 reduce（partial 全复用）
        md = (self.out / "summary.md").read_text(encoding="utf-8").replace("## 观点", "## 观X")
        (self.out / "summary.md").write_text(md, encoding="utf-8")
        chat2 = ChatRecorder()
        self._run(chat2)
        self.assertEqual(len(chat2.map_prompts), 0)
        self.assertEqual(len(chat2.reduce_prompts), 1)
        self.assertTrue(validate_sections((self.out / "summary.md").read_text(encoding="utf-8")))
        # 无半成品残留
        self.assertEqual(list(self.out.glob("*.tmp")), [])
        self.assertEqual(list((self.out / "summary").glob("*.tmp")), [])

    # ---- 验收 A-7：开关组合（DR-M2-01/10）----
    def test_switch_combinations(self):
        events: list[str] = []
        hook = lambda stage, msg: events.append(msg)  # noqa: E731

        # 全新任务 + summarize=false → 无 summary.md
        mock = MockSummarizer()
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=mock, summarize=False, on_event=hook)
        self.assertFalse((self.out / "summary.md").exists())
        self.assertEqual(mock.calls, 0)
        self.assertTrue(any("已关闭摘要" in m for m in events))

        # 开启摘要跑一遍 → 产出 summary.md
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=mock, on_event=hook)
        self.assertTrue((self.out / "summary.md").exists())
        self.assertEqual(mock.calls, 1)

        # 已有摘要 + run --no-summary 重跑 → 旧摘要保留并提示（DR-M2-10）
        events.clear()
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=mock, summarize=False, on_event=hook)
        self.assertTrue((self.out / "summary.md").exists())
        self.assertEqual(mock.calls, 1)  # 未再调摘要
        self.assertTrue(any("旧摘要仍保留" in m for m in events))

        # done + summarize=false 的 resume → no-op
        events.clear()
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=mock, summarize=False, on_event=hook)
        self.assertEqual(mock.calls, 1)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")

        # done + summarize=true + 缺 summary.md → 自动补摘要
        (self.out / "summary.md").unlink()
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=mock, on_event=hook)
        self.assertEqual(mock.calls, 2)
        self.assertTrue((self.out / "summary.md").exists())

    # ---- 验收 A-8：未配置 LLM ----
    def test_unconfigured_llm(self):
        events: list[str] = []
        hook = lambda stage, msg: events.append(msg)  # noqa: E731
        unconfigured = OpenAICompatSummarizer(LLMConfig())  # 三要素全空
        self.assertFalse(unconfigured.is_configured)
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=unconfigured, on_event=hook)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        self.assertFalse((self.out / "summary.md").exists())
        self.assertTrue(any("LLM 未配置" in m for m in events))
        # resume 补摘要：提示未配置且不报错
        events.clear()
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=unconfigured, on_event=hook)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        self.assertTrue(any("LLM 未配置" in m for m in events))


if __name__ == "__main__":
    unittest.main()
