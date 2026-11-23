"""固定长度 + 重叠带分块（M1 默认策略）。

动机：盲切会把跨界句子拦腰截断（块尾缺尾巴、块头缺起音，
标点模型在断口处还会误判句读）。重叠带让每句话在它"开始"的
那块里保有完整音频；合并时只采纳信任区（名义区间）内的句段，
重叠区产生的重复/残缺识别结果自然被丢弃。

代价：识别量增加约 2×overlap/chunk_seconds（默认 5/600 ≈ 1.7%）。
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from ..deps import require_tools
from ..models import ChunkPlan, ChunkResult, Segment

_EPS = 1e-6


class FixedOverlapSegmenter:
    def __init__(self, chunk_seconds: int = 600, overlap_seconds: int = 5):
        if chunk_seconds < 30:
            raise ValueError("chunk_seconds 至少 30")
        if overlap_seconds < 0 or overlap_seconds >= chunk_seconds / 2:
            raise ValueError("overlap_seconds 必须 >= 0 且小于块长的一半")
        self.chunk_seconds = chunk_seconds
        self.overlap_seconds = overlap_seconds

    # ---- 纯逻辑：可单测 ----

    def plan(self, duration: float) -> list[ChunkPlan]:
        if duration <= 0:
            raise ValueError("音频时长必须为正")
        n = max(1, math.ceil(duration / self.chunk_seconds))
        plans: list[ChunkPlan] = []
        for i in range(n):
            nominal_start = i * self.chunk_seconds
            nominal_end = min(duration, (i + 1) * self.chunk_seconds)
            window_start = max(0.0, nominal_start - (self.overlap_seconds if i > 0 else 0))
            window_end = min(duration, nominal_end + (self.overlap_seconds if i < n - 1 else 0))
            plans.append(
                ChunkPlan(
                    index=i,
                    window_start=float(window_start),
                    window_end=float(window_end),
                    trust_start=float(nominal_start),
                    trust_end=float(nominal_end),
                    name=f"chunk_{i:04d}.wav",
                )
            )
        return plans

    def merge(self, plans: list[ChunkPlan], results: list[ChunkResult]) -> list[Segment]:
        """把各块的块内相对时间结果合并到全局时间轴，并按信任区去重。"""
        merged: list[Segment] = []
        for plan, result in zip(plans, results):
            for seg in result.segments:
                global_start = seg.start + plan.window_start
                global_end = seg.end + plan.window_start
                if plan.trust_start - _EPS <= global_start < plan.trust_end - _EPS:
                    merged.append(Segment(global_start, global_end, seg.text))
        merged.sort(key=lambda s: s.start)
        return merged

    def signature(self) -> dict:
        return {
            "name": "fixed_overlap",
            "chunk_seconds": self.chunk_seconds,
            "overlap_seconds": self.overlap_seconds,
        }

    # ---- 落盘：ffmpeg 按窗口精确截取 ----

    def materialize(self, audio: Path, plans: list[ChunkPlan], out_dir: Path) -> list[Path]:
        ffmpeg = require_tools("ffmpeg")["ffmpeg"]
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: list[Path] = []
        for plan in plans:
            target = out_dir / plan.name
            paths.append(target)
            if target.exists() and target.stat().st_size > 44:
                continue  # 幂等：已切好的块跳过
            duration = plan.window_end - plan.window_start
            subprocess.run(
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-ss", f"{plan.window_start:.3f}",
                    "-t", f"{duration:.3f}",
                    "-i", str(audio),
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
                    str(target),
                ],
                check=True,
            )
        return paths
