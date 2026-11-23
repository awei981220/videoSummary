"""ffmpeg 音频处理：探测时长、归一化为 16kHz 单声道 PCM。

为什么是这个规格：16kHz 覆盖人声有效频带（奈奎斯特余量充足），
数据量只有 48kHz 的 1/3；单声道再减半；s16le PCM 无压缩、
可按字节偏移随机访问，是 ASR 模型的标准输入。
"""

from __future__ import annotations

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


def normalize(media: Path, audio: Path) -> None:
    """提取音轨并归一化为 16kHz 单声道 s16le WAV。幂等。"""
    if audio.exists() and audio.stat().st_size > 44:
        return
    ffmpeg = require_tools("ffmpeg")["ffmpeg"]
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(media),
            "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", str(audio),
        ],
        check=True,
    )
