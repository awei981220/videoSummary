"""ffmpeg 音频处理：探测时长、归一化为 16kHz 单声道 PCM。

为什么是这个规格：16kHz 覆盖人声有效频带（奈奎斯特余量充足），
数据量只有 48kHz 的 1/3；单声道再减半；s16le PCM 无压缩、
可按字节偏移随机访问，是 ASR 模型的标准输入。

FfmpegAudioBackend 实现 audio.base.AudioBackend 协议（v1.1，DR-01）；
模块级函数保留为便捷入口。

v1.2（DR-09/CR-12/CR-13）：归一化写临时文件后 os.replace（不留半写产物）；
content_hash 提供内容级缓存键，上游内容变化时下游缓存自动失效。
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

from ..deps import require_tools


def probe_duration(path: Path) -> float:
    ffprobe = require_tools("ffprobe")["ffprobe"]
    result = subprocess.run(
        [
            ffprobe, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True, text=True, capture_output=True, encoding="utf-8", errors="replace",
    )
    return float(result.stdout.strip())


def probe_ok(path: Path) -> bool:
    """媒体是否可读（可探测到正时长）。不可读/缺工具时返回 False。"""
    try:
        return probe_duration(path) > 0
    except Exception:
        return False


def content_hash(path: Path) -> str:
    """文件内容的 SHA-256（分块流式读取）。内容级缓存键：内容变则哈希变。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def normalize(media: Path, audio: Path, *, force: bool = False) -> None:
    """提取音轨并归一化为 16kHz 单声道 s16le WAV。幂等；force 时重转。

    原子写：先输出到临时文件再 os.replace，进程中断不留半写 audio.wav。
    """
    if not force and audio.exists() and audio.stat().st_size > 44:
        return
    ffmpeg = require_tools("ffmpeg")["ffmpeg"]
    tmp = audio.with_name(f"{audio.stem}.part.wav")
    try:
        subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(media),
                "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le", str(tmp),
            ],
            check=True,
        )
        os.replace(tmp, audio)
    finally:
        tmp.unlink(missing_ok=True)  # 失败时清理半成品


class FfmpegAudioBackend:
    """AudioBackend 协议的 ffmpeg 实现。"""

    def probe_duration(self, path: Path) -> float:
        return probe_duration(path)

    def probe_ok(self, path: Path) -> bool:
        return probe_ok(path)

    def normalize(self, media: Path, audio: Path, *, force: bool = False) -> None:
        normalize(media, audio, force=force)
