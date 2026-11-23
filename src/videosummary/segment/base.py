"""分块器接口：把归一化后的音频切成可独立识别的块。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import ChunkPlan


class Segmenter(Protocol):
    """分块策略协议。实现：fixed_overlap（M1）；规划中：vad_aware（v0.3）。"""

    def plan(self, duration: float) -> list[ChunkPlan]:
        """根据音频时长计算分块计划（纯逻辑，不触碰文件）。"""
        ...

    def materialize(self, audio: Path, plans: list[ChunkPlan], out_dir: Path) -> list[Path]:
        """按计划从音频中切出块文件，幂等（已存在的块跳过）。"""
        ...
