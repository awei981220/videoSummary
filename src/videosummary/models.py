"""videoSummary 核心数据模型（纯数据，无第三方依赖）。"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any


class JobStage(str, enum.Enum):
    """任务状态机。非终态（DONE/FAILED）的任务可断点续跑。"""

    QUEUED = "queued"
    DOWNLOADING = "downloading"
    NORMALIZING = "normalizing"
    SEGMENTING = "segmenting"
    TRANSCRIBING = "transcribing"
    SUMMARIZING = "summarizing"
    DONE = "done"
    FAILED = "failed"

    @property
    def is_terminal(self) -> bool:
        return self in (JobStage.DONE, JobStage.FAILED)


@dataclass
class Segment:
    """一条句级转写，时间为全局时间轴秒数。"""

    start: float
    end: float
    text: str

    def to_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "text": self.text}


@dataclass
class ChunkPlan:
    """一个分块的切分计划（纯逻辑，可单测）。

    window_*: 实际切出的音频窗口（含重叠带）
    trust_*:  信任区（名义区间），合并时只采纳起点落在信任区内的句段
    """

    index: int
    window_start: float
    window_end: float
    trust_start: float
    trust_end: float
    name: str  # chunk_0000.wav


@dataclass
class ChunkResult:
    """单块 ASR 结果。segments 的时间是块内窗口相对时间。

    chunk_hash：块文件内容哈希（v1.2，DR-09），缓存复用时一并校验，
    上游重切/内容变化后旧缓存自动失效。
    """

    text: str
    segments: list[Segment] = field(default_factory=list)
    cache_signature: dict[str, Any] = field(default_factory=dict)
    chunk_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "segments": [s.to_dict() for s in self.segments],
            "cache_signature": self.cache_signature,
            "chunk_hash": self.chunk_hash,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChunkResult":
        return cls(
            text=data.get("text", ""),
            segments=[Segment(**s) for s in data.get("segments", [])],
            cache_signature=data.get("cache_signature", {}),
            chunk_hash=data.get("chunk_hash", ""),
        )
