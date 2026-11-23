"""固定长度 + 重叠带分块（M1 默认策略）。

动机：盲切会把跨界句子拦腰截断（块尾缺尾巴、块头缺起音，
标点模型在断口处还会误判句读）。重叠带让每句话在它"开始"的
那块里保有完整音频；合并时只采纳信任区（名义区间）内的句段，
重叠区产生的重复/残缺识别结果自然被丢弃。

代价：识别量增加约 2×overlap/chunk_seconds（默认 5/600 ≈ 1.7%）。

续跑契约（docs/DESIGN.md §4.1.1）：每块附 sidecar（chunk_XXXX.json），
记录 segmenter 签名 / 窗口 / 音频时长；复用前校验，不匹配则重切，
杜绝"旧块错配导致逐字稿缺口"（CR-01）。
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from ..audio.ffmpeg import content_hash, probe_duration
from ..deps import require_tools
from ..models import ChunkPlan, ChunkResult, Segment

_EPS = 1e-6
#: 时长校验容差（秒）：ffprobe 对同一文件的探测结果可能有微小时基差异
_DURATION_TOLERANCE = 0.05
#: 块自身时长与窗口长度的容差（秒）：切片精度受时间基影响，适当放宽
_WINDOW_TOLERANCE = 0.1


def _sidecar_valid(
    data: dict, plan: ChunkPlan, signature: dict, audio_duration: float, audio_hash: str
) -> bool:
    """sidecar 元数据是否与当前计划/签名/源音频匹配（纯逻辑，可单测）。

    v1.2（DR-09）：audio_duration/audio_hash 指**源音频**；
    chunk_duration 指**块自身**可解码时长，由 sidecar_matches 现场 probe 复核。
    """
    try:
        return (
            data.get("segmenter") == signature
            and abs(float(data["window_start"]) - plan.window_start) < _EPS * 1000
            and abs(float(data["window_end"]) - plan.window_end) < _EPS * 1000
            and abs(float(data["audio_duration"]) - audio_duration) < _DURATION_TOLERANCE
            and data.get("audio_hash") == audio_hash
            and float(data["chunk_duration"]) > 0
        )
    except (KeyError, TypeError, ValueError):
        return False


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

    # ---- 落盘：ffmpeg 按窗口精确截取；sidecar + 现场 probe 双重校验 ----

    def sidecar_matches(
        self,
        out_dir: Path,
        plan: ChunkPlan,
        audio_duration: float,
        audio_hash: str,
        *,
        probe=probe_duration,
    ) -> bool:
        """已存在的块文件是否可直接复用（v1.2：元数据匹配 + 现场 probe 块自身时长）。

        probe 可注入，便于纯逻辑单测（CR-12 回归：截断/损坏块必须判失效）。
        """
        chunk = out_dir / plan.name
        if not chunk.exists() or chunk.stat().st_size <= 44:
            return False
        sidecar = out_dir / f"{chunk.stem}.json"
        if not sidecar.exists():
            return False
        try:
            data = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not _sidecar_valid(data, plan, self.signature(), audio_duration, audio_hash):
            return False
        try:
            chunk_duration = float(probe(chunk))
        except Exception:
            return False  # 块自身不可解码 → 重切
        window = plan.window_end - plan.window_start
        return (
            abs(chunk_duration - float(data["chunk_duration"])) < _DURATION_TOLERANCE
            and abs(chunk_duration - window) < _WINDOW_TOLERANCE
        )

    def materialize(self, audio: Path, plans: list[ChunkPlan], out_dir: Path) -> list[Path]:
        ffmpeg = require_tools("ffmpeg")["ffmpeg"]
        duration = probe_duration(audio)
        audio_hash = content_hash(audio)
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: list[Path] = []
        for plan in plans:
            target = out_dir / plan.name
            paths.append(target)
            if self.sidecar_matches(out_dir, plan, duration, audio_hash):
                continue  # 幂等：元数据与块自身都通过校验才复用
            window = plan.window_end - plan.window_start
            subprocess.run(
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-ss", f"{plan.window_start:.3f}",
                    "-t", f"{window:.3f}",
                    "-i", str(audio),
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
                    str(target),
                ],
                check=True,
            )
            sidecar = {
                "segmenter": self.signature(),
                "window_start": plan.window_start,
                "window_end": plan.window_end,
                "audio_duration": duration,   # 源音频时长
                "audio_hash": audio_hash,     # 源音频内容哈希
                "chunk_duration": probe_duration(target),  # 块自身可解码时长
            }
            (out_dir / f"{target.stem}.json").write_text(
                json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        return paths
