"""音频处理接口（v1.1，DR-01：Audio 是五个 Protocol 接口之一）。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class AudioBackend(Protocol):
    """音频探测与归一化。实现：ffmpeg（M1）。"""

    def probe_duration(self, path: Path) -> float:
        """返回媒体时长（秒）；不可读时抛异常。"""
        ...

    def probe_ok(self, path: Path) -> bool:
        """媒体是否可读（可探测到正时长）。用于续跑产物校验。"""
        ...

    def normalize(self, media: Path, audio: Path, *, force: bool = False) -> None:
        """提取音轨并归一化为 16kHz 单声道 s16le WAV。force=True 时无视已有产物。"""
        ...
