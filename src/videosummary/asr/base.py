"""ASR 后端接口。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import ChunkPlan, ChunkResult


class ASRBackend(Protocol):
    """语音识别后端。实现：funasr_local（M1）；可扩展 faster-whisper。"""

    def transcribe(
        self,
        chunks: list[tuple[ChunkPlan, Path]],
        asr_dir: Path,
        *,
        language: str | None = None,
        hotwords: list[str] | None = None,
    ) -> list[ChunkResult]:
        """逐块识别。segments 的时间是块内窗口相对时间。结果按块缓存，幂等。"""
        ...

    def all_cached(
        self,
        chunks: list[tuple[ChunkPlan, Path]],
        asr_dir: Path,
        *,
        language: str | None = None,
        hotwords: list[str] | None = None,
    ) -> bool:
        """所有块的缓存是否都命中当前签名（续跑起点检测用，纯校验）。"""
        ...
