"""Pipeline 编排：ingest → normalize → segment → transcribe → summarize。

每个阶段幂等：产物已存在就跳过，因此断点续跑 = 重跑同一命令。
状态迁移写入 job.json，on_event 回调供 CLI 打印 / Web SSE 推送。
"""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .asr.funasr_local import FunAsrLocalBackend
from .audio import ffmpeg as audio_ops
from .config import load_config
from .deps import require_tools
from .ingest.base import is_url
from .ingest.local import LocalFileIngester
from .ingest.ytdlp import YtDlpIngester
from .models import JobStage
from .segment.fixed_overlap import FixedOverlapSegmenter
from .storage.jobs import Job
from .summarize.openai_compat import OpenAICompatSummarizer
from .transcript import write_transcript

EventHook = Callable[[JobStage, str], None]


def _noop(stage: JobStage, message: str) -> None:
    pass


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
) -> Path:
    """端到端执行，返回 transcript.txt 路径。"""
    output = output_dir.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    job_path = output / "job.json"
    job = Job.load_existing(output) if job_path.exists() else Job.create(output, source)

    try:
        # ① 接入：URL → 下载；本地文件 → 直接引用
        job.set_stage(JobStage.DOWNLOADING)
        on_event(JobStage.DOWNLOADING, source)
        ingester = YtDlpIngester() if is_url(source) else LocalFileIngester()
        media, source_info = ingester.fetch(source, output / "source")

        # ② 归一化：任意音轨 → 16kHz 单声道 s16le WAV
        job.set_stage(JobStage.NORMALIZING)
        on_event(JobStage.NORMALIZING, str(media))
        audio = output / "audio.wav"
        audio_ops.normalize(media, audio)
        duration = audio_ops.probe_duration(audio)

        # ③ 分块：固定长度 + 重叠带（消除边界识别损伤）
        job.set_stage(JobStage.SEGMENTING)
        segmenter = FixedOverlapSegmenter(chunk_seconds, overlap_seconds)
        plans = segmenter.plan(duration)
        on_event(JobStage.SEGMENTING, f"{len(plans)} 块，每块 {chunk_seconds}s+{overlap_seconds}s 重叠")
        chunk_paths = segmenter.materialize(audio, plans, output / "chunks")

        # ④ 识别：FunASR 本地三模型流水线，逐块缓存
        job.set_stage(JobStage.TRANSCRIBING, progress=0.0)
        backend = FunAsrLocalBackend(segmenter_signature=segmenter.signature())
        chunks = list(zip(plans, chunk_paths))
        results = backend.transcribe(
            chunks, output / "asr", language=language, hotwords=hotwords
        )
        on_event(JobStage.TRANSCRIBING, f"识别完成，共 {sum(len(r.segments) for r in results)} 句")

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

        # ⑥ 摘要：LLM 未配置则明确跳过（M2 完整实现）
        cfg = load_config()
        summarizer = OpenAICompatSummarizer(cfg.llm)
        if summarize and summarizer.is_configured:
            job.set_stage(JobStage.SUMMARIZING)
            on_event(JobStage.SUMMARIZING, "")
            summary = summarizer.summarize(segments, title=metadata["title"])
            (output / "summary.md").write_text(summary, encoding="utf-8")
        elif summarize:
            on_event(JobStage.SUMMARIZING, "LLM 未配置，跳过摘要（配置后可用 resume 补齐）")

        # ⑦ 运行清单
        manifest = metadata | {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "chunk_count": len(plans),
        }
        (output / "run.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        job.set_stage(JobStage.DONE, progress=1.0)
        on_event(JobStage.DONE, str(txt_path))
        return txt_path
    except Exception as exc:
        job.set_stage(JobStage.FAILED, error=str(exc))
        raise
