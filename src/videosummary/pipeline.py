"""Pipeline 编排：ingest → normalize → segment → transcribe → summarize。

续跑契约（docs/DESIGN.md §4.1.1）：启动时逐阶段校验产物有效性，
跳过仍有效的阶段，从第一个失效阶段继续（级联失效：某阶段失效则
下游全部重跑）；job.json 的 stage 只随实际执行的阶段推进，不回退。

运行参数持久化在 job.json 的 params 字段；resume 读取 params 执行。
复用已有任务目录时 source 不同 → fail fast（CR-02）。

启动轻量自检（v1.9 §4.5，DR-M3-04）：先按逐阶段产物校验结果计算本次
实际执行的阶段集，再按阶段集判定所需工具（downloading→yt-dlp；
normalizing/segmenting→ffmpeg+ffprobe；transcribing→funasr，解释器
口径同 doctor；summarizing→无外部依赖）。纯补摘要/全缓存复用不检查
ffmpeg 与 funasr；产物探测需 ffprobe，ffprobe 缺失即视为对应阶段失效。
缺所需工具 → EnvironmentMissingError（CLI 映射退出码 2），发生在任何
任务产物写入之前（不创建/不改动任务）。
"""

from __future__ import annotations

import json
import os
import platform
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

from .asr.funasr_local import FunAsrLocalBackend
from .audio.ffmpeg import FfmpegAudioBackend, content_hash
from .config import load_config
from .deps import EnvironmentMissingError, locate_tool
from .doctor import (
    current_has_funasr,
    funasr_bootstrap_command,
    funasr_status,
    restart_command,
)
from .events import EventSink
from .ingest.base import is_url
from .ingest.local import LocalFileIngester
from .ingest.ytdlp import YtDlpIngester, find_downloaded_media, read_source_info
from .models import JobStage
from .segment.fixed_overlap import FixedOverlapSegmenter
from .storage.jobs import Job
from .summarize.openai_compat import OpenAICompatSummarizer
from .transcript import write_transcript

EventHook = Callable[[JobStage, str], None]
ToolLocator = Callable[[str], "str | None"]


def _noop(stage: JobStage, message: str) -> None:
    pass


def _normalize_source(source: str) -> str:
    """source 归一化：URL 保留原文；本地路径 resolve 成绝对路径（CR-14），
    避免同一文件的不同写法被误判为来源不同。"""
    if is_url(source):
        return source
    return str(Path(source).expanduser().resolve())


@dataclass
class _Assessment:
    """产物有效性评估（只读，不删除/不写入任何任务产物，DR-M3-04）。"""

    media: Path | None
    source_info: dict
    duration: float
    plans: list
    audio_ok: bool
    chunks_ok: bool
    asr_ok: bool

    @property
    def needs_download(self) -> bool:
        return self.media is None

    @property
    def needs_normalize(self) -> bool:
        return self.needs_download or not self.audio_ok

    @property
    def needs_segment(self) -> bool:
        return self.needs_normalize or not self.chunks_ok

    @property
    def needs_transcribe(self) -> bool:
        return self.needs_segment or not self.asr_ok


def _assess_artifacts(
    output: Path,
    source: str,
    *,
    audio_backend,
    segmenter,
    asr_backend,
    language: str | None,
    hotwords: list[str] | None,
) -> _Assessment:
    """逐阶段产物校验（§4.1.1）。只读：损坏产物留给对应执行阶段处理。

    产物探测需要 ffprobe；ffprobe 缺失时探测抛错被吞为「失效」，对应阶段
    纳入本次阶段集（§4.5 启动自检口径）。
    """
    source_dir = output / "source"
    media: Path | None = None
    source_info: dict = {}
    if is_url(source):
        found = find_downloaded_media(source_dir)
        if found is not None and audio_backend.probe_ok(found):
            media, source_info = found, read_source_info(source_dir, source)
    else:
        candidate = Path(source)
        if candidate.is_file():
            media, source_info = candidate, {"title": candidate.stem}

    audio = output / "audio.wav"
    duration = 0.0
    if audio.exists():
        try:
            duration = audio_backend.probe_duration(audio)
        except Exception:
            duration = 0.0  # CR-13：损坏/半写产物视为失效，重归一化
    audio_ok = duration > 0
    audio_hash = content_hash(audio) if audio_ok else ""
    plans = segmenter.plan(duration) if audio_ok else []
    chunks_ok = audio_ok and all(
        segmenter.sidecar_matches(output / "chunks", p, duration, audio_hash) for p in plans
    )
    asr_ok = chunks_ok and asr_backend.all_cached(
        [(p, output / "chunks" / p.name) for p in plans],
        output / "asr",
        language=language,
        hotwords=hotwords,
    )
    return _Assessment(media, source_info, duration, plans, audio_ok, chunks_ok, asr_ok)


def _preflight(
    source: str,
    output: Path,
    assessment: _Assessment,
    *,
    summarize: bool,
    default_asr: bool,
    tool_locator: ToolLocator | None,
    env: Mapping[str, str] | None,
    funasr_probe=None,
) -> None:
    """启动轻量自检（DR-M3-04）：按阶段集判定所需工具，缺失即 fail fast。

    在本函数抛出 EnvironmentMissingError 之前，run_pipeline 不得写入任何
    任务产物（§4.5：退出码 2 = 环境缺失，未创建/未改动任务）。
    """
    locate = tool_locator or locate_tool
    lines: list[str] = []

    tools: list[str] = []
    if assessment.needs_download and is_url(source):
        tools.append("yt-dlp")
    if assessment.needs_normalize or assessment.needs_segment:
        tools += ["ffmpeg", "ffprobe"]
    for tool in dict.fromkeys(tools):
        if locate(tool) is None:
            lines.append(f"缺少外部工具: {tool}（v2s doctor --fix 可自动下载安装）")

    # funasr 仅默认 ASR 后端需要（注入后端自解释其依赖）；解释器口径同 doctor
    if assessment.needs_transcribe and default_asr:
        ok, detail, selected = funasr_status(env=env, probe=funasr_probe)
        if not current_has_funasr():
            if ok:
                # 当前缺、选定具备 → fail fast + 可执行重启命令（DR-M3-03）
                if (output / "job.json").exists():
                    argv = ["resume", str(output)]
                else:
                    argv = ["run", source, "-o", str(output)]
                    if not summarize:
                        argv.append("--no-summary")
                lines.append(
                    "当前解释器缺少 funasr/torch，选定解释器具备；请使用重启命令执行：\n  "
                    + restart_command(selected, argv)
                )
            else:
                lines.append(
                    f"缺少 funasr/torch（仅转写需要）：{detail}\n  "
                    + funasr_bootstrap_command()
                )

    if lines:
        raise EnvironmentMissingError(
            ["环境缺失，未创建/改动任何任务产物（退出码 2）：", *lines]
        )


def run_pipeline(
    source: str,
    output_dir: Path,
    *,
    language: str | None = None,
    hotwords: list[str] | None = None,
    chunk_seconds: int = 600,
    overlap_seconds: int = 5,
    summarize: bool = True,
    on_event: EventHook = _noop,
    audio_backend=None,
    segmenter=None,
    asr_backend=None,
    summarizer=None,
    ingester=None,
    tool_locator: ToolLocator | None = None,
    funasr_probe=None,
    env: Mapping[str, str] | None = None,
    event_writer=None,
    llm_transport=None,
    llm_sleep_fn=None,
) -> Path:
    """端到端执行，返回 transcript.txt 路径。

    audio_backend / segmenter / asr_backend / summarizer / ingester 可注入替换
    实现（默认 FfmpegAudioBackend / FixedOverlapSegmenter / FunAsrLocalBackend /
    OpenAICompatSummarizer / 按 source 类型选 YtDlp|LocalFileIngester），供测试
    与未来扩展使用（D-08 接口可替换；summarizer 注入点见 docs/DESIGN.md §4.3，
    DR-M2-05）。tool_locator / funasr_probe / env 为启动自检的注入缝
    （DR-M3-04 验收）。

    M5（v1.15 §4.1/§4.3）：event_writer 为 events.log 落盘缝（默认追加写
    `<任务目录>/events.log`，EventSink 补 v/ts/run_id/seq）；llm_transport /
    llm_sleep_fn 仅在默认构造 summarizer 时透传（显式注入 summarizer 时忽略），
    供验收走生产默认构造路径（DR-M5-08）。
    """
    output = output_dir.expanduser().resolve()
    source = _normalize_source(source)

    default_asr = asr_backend is None
    audio_backend = audio_backend or FfmpegAudioBackend()
    segmenter = segmenter or FixedOverlapSegmenter(chunk_seconds, overlap_seconds)
    asr_backend = asr_backend or FunAsrLocalBackend(segmenter_signature=segmenter.signature())

    # ---- CR-02 source 护栏（只读，先于任何工具介入与产物写入）----
    job_path = output / "job.json"
    if job_path.exists():
        existing_source = Job.load_existing(output).read().get("source")
        if _normalize_source(existing_source) != source:
            raise RuntimeError(
                f"输出目录已有任务且来源不同：\n  已有: {existing_source}\n  本次: {source}\n"
                "请更换 -o 目录，或确认后删除旧任务目录。"
            )

    # ---- 启动自检：只读评估产物 → 按阶段集判定所需工具（DR-M3-04）----
    assessment = _assess_artifacts(
        output,
        source,
        audio_backend=audio_backend,
        segmenter=segmenter,
        asr_backend=asr_backend,
        language=language,
        hotwords=hotwords,
    )
    _preflight(
        source,
        output,
        assessment,
        summarize=summarize,
        default_asr=default_asr,
        tool_locator=tool_locator,
        env=env,
        funasr_probe=funasr_probe,
    )

    # ---- 自检通过后才允许写入任务产物 ----
    output.mkdir(parents=True, exist_ok=True)
    sink = EventSink(output, on_event, event_writer)  # M5：事件唯一出口（§4.1）
    params = {
        "chunk_seconds": chunk_seconds,
        "overlap_seconds": overlap_seconds,
        "language": language,
        "hotwords": hotwords,
        "summarize": summarize,
    }

    if job_path.exists():
        job = Job.load_existing(output)
        job.update_params(params)  # source 相同：以本次参数为准，产物按签名失效
    else:
        job = Job.create(output, source, params)

    try:
        # ---- 续跑起点：复用自检阶段的只读评估结果 ----
        media = assessment.media
        source_info = assessment.source_info
        audio = output / "audio.wav"
        duration = assessment.duration
        plans = assessment.plans
        dirty = False  # 级联失效：某阶段重跑后，下游一律重跑

        # ① 接入：URL → 下载；本地文件 → 直接引用
        if media is None:
            job.set_stage(JobStage.DOWNLOADING)
            sink.stage_event(JobStage.DOWNLOADING, source)
            source_dir = output / "source"
            fetcher = ingester or (YtDlpIngester() if is_url(source) else LocalFileIngester())
            media, source_info = fetcher.fetch(source, source_dir)
            dirty = True
        else:
            sink.stage_event(JobStage.DOWNLOADING, f"复用已有媒体: {media.name}")

        # ② 归一化：任意音轨 → 16kHz 单声道 s16le WAV
        if dirty or not assessment.audio_ok:
            job.set_stage(JobStage.NORMALIZING)
            sink.stage_event(JobStage.NORMALIZING, str(media))
            audio_backend.normalize(media, audio, force=True)
            duration = audio_backend.probe_duration(audio)
            plans = segmenter.plan(duration)
            dirty = True
        else:
            sink.stage_event(JobStage.NORMALIZING, f"复用 audio.wav（{duration:.1f}s）")

        # ③ 分块：固定长度 + 重叠带；materialize 逐块 sidecar 校验，失效块自动重切
        if dirty or not assessment.chunks_ok:
            job.set_stage(JobStage.SEGMENTING)
            dirty = True
        sink.stage_event(JobStage.SEGMENTING, f"{len(plans)} 块，每块 {chunk_seconds}s+{overlap_seconds}s 重叠")
        chunk_paths = segmenter.materialize(audio, plans, output / "chunks")

        # ④ 识别：FunASR 本地三模型流水线，逐块缓存（签名一致才复用）
        if dirty or not assessment.asr_ok:
            job.set_stage(JobStage.TRANSCRIBING, progress=0.0)
            # AR-M4-01 附带修复：进入转写即发事件（此前仅完成时发，
            # SSE 详情区会从 segmenting 直跳 summarizing，与阶段不一致）
            sink.stage_event(JobStage.TRANSCRIBING, f"转写中，共 {len(plans)} 块…")
        chunks = list(zip(plans, chunk_paths))
        results = asr_backend.transcribe(
            chunks, output / "asr", language=language, hotwords=hotwords
        )
        sink.stage_event(JobStage.TRANSCRIBING, f"识别完成，共 {sum(len(r.segments) for r in results)} 句")

        # ⑤ 合并：信任区过滤重叠带的重复/残缺识别结果
        segments = segmenter.merge(plans, results)
        metadata = {
            "source": source if is_url(source) else media.name,
            "source_kind": "url" if is_url(source) else "local_file",
            "title": source_info.get("title") or media.stem,
            "duration_seconds": duration,
            "language": language or "auto",
            "hotwords": hotwords,
            "segmenter": segmenter.signature(),
            "backend": "funasr",
            "device": "cpu",
        }
        txt_path, _ = write_transcript(output, segments, metadata)

        # ⑥ 摘要（M2，docs/DESIGN.md §4.3 / §2 / §4.1.1 规则 1）
        cfg = load_config()
        if summarizer is None:
            # M5 生产默认路径接线（DR-M5-08）：默认构造时自动注入 event_hook，
            # CLI/Web 零改动获得 LLM 调用级事件；llm_transport/llm_sleep_fn
            # 仅此路径透传（验收用）。
            summarizer = OpenAICompatSummarizer(
                cfg.llm,
                language=language,
                event_hook=sink.llm_event,
                transport=llm_transport,
                sleep_fn=llm_sleep_fn,
            )
        elif getattr(summarizer, "event_hook", "missing") is None:
            # 显式注入但未带 hook 的 OpenAICompatSummarizer：自动接线，保证
            # events.log 的 LLM 事件完整（mock 无该属性则跳过）
            summarizer.event_hook = sink.llm_event
        summary_md = output / "summary.md"
        summary_valid_fn = getattr(summarizer, "summary_valid", None)
        if not summarize:
            # DR-M2-01：--no-summary 优先级最高；DR-M2-10：旧摘要保留并提示
            note = "已关闭摘要（summarize=false）"
            if summary_md.exists():
                note += "；旧摘要仍保留在任务目录（summary.md）"
            sink.stage_event(JobStage.SUMMARIZING, note)
        elif not getattr(summarizer, "is_configured", True):
            sink.stage_event(JobStage.SUMMARIZING, "LLM 未配置，跳过摘要（配置后可用 resume 补齐）")
        elif summary_md.exists() and callable(summary_valid_fn) and summary_valid_fn(output, segments):
            sink.stage_event(JobStage.SUMMARIZING, "复用已有 summary.md（summary_key 一致）")
        else:
            job.set_stage(JobStage.SUMMARIZING)
            sink.stage_event(JobStage.SUMMARIZING, "map-reduce 摘要中…")
            summarizer.summarize(segments, output, title=metadata["title"])
            sink.stage_event(JobStage.SUMMARIZING, "摘要完成：summary.md")

        # ⑦ 运行清单（model 取自实际摘要器签名而非全局配置，CR-M2-04）
        sig_fn = getattr(summarizer, "signature", None)
        llm_model = (sig_fn().get("model") if callable(sig_fn) else None) or cfg.llm.model or None
        manifest = metadata | {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "chunk_count": len(plans),
            "params": params,
            "llm_model": llm_model,  # model 可入清单；api_key 永不落盘（§4.3）
            "status": "done",  # v1.15：成功/失败均写 run.json
        }
        _atomic_write_json(output / "run.json", manifest)
        job.set_stage(JobStage.DONE, progress=1.0)
        sink.stage_event(JobStage.DONE, str(txt_path))
        return txt_path
    except Exception as exc:
        failed_stage = job.read().get("stage") if job.path.exists() else None
        job.set_stage(JobStage.FAILED, error=str(exc))
        # M5 失败终态事件（DR-M5-10）：统一经 EventSink 发出，error 为脱敏口径
        sink.stage_event(JobStage.FAILED, str(exc))
        # M5 失败也写 run.json（v1.15 §4.1）：从简但含定位；写失败不掩盖原异常
        try:
            _atomic_write_json(
                output / "run.json",
                {
                    "status": "failed",
                    "failed_stage": failed_stage,
                    "error": str(exc),
                    "source": source,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "platform": platform.platform(),
                    "python": sys.version.split()[0],
                    "params": params,
                },
            )
        except Exception:
            pass
        raise


def _atomic_write_json(path: Path, data: dict) -> None:
    """临时文件 + os.replace，不留半写产物（与各阶段产物同一纪律）。"""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
