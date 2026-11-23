"""分块器接口：把归一化后的音频切成可独立识别的块。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import ChunkPlan, ChunkResult, Segment


class Segmenter(Protocol):
    """分块策略协议（v1.1，DR-01：四方法契约）。

    实现：fixed_overlap（M1）；规划中：vad_aware（v0.3）。
    """

    def plan(self, duration: float) -> list[ChunkPlan]:
        """根据音频时长计算分块计划（纯逻辑，不触碰文件）。"""
        ...

    def materialize(self, audio: Path, plans: list[ChunkPlan], out_dir: Path) -> list[Path]:
        """按计划从音频中切出块文件，逐块 sidecar 校验，幂等。"""
        ...

    def merge(self, plans: list[ChunkPlan], results: list[ChunkResult]) -> list[Segment]:
        """把块内相对时间的结果合并到全局时间轴，并按信任区过滤。"""
        ...

    def signature(self) -> dict:
        """分块器签名（策略名 + 参数），用于 chunks sidecar 与 ASR 缓存键。"""
        ...
