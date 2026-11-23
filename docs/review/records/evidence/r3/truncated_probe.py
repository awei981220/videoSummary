"""R3 复核：真实 ffprobe 能否识别“WAV 头声明完整、数据被截断”的块。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/r3/truncated_probe.py

预期：完整文件 10.0s；截断文件约 3.33s（不是 10.0）。因此 sidecar 的
chunk_duration 现场 probe 能识别截断块，CR-12 的修复对 WAV 有效。
"""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

from videosummary.audio.ffmpeg import probe_duration  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-trunc"
BASE.mkdir(parents=True, exist_ok=True)
full = BASE / "full.wav"
sr = 16000

with wave.open(str(full), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    frames = bytearray()
    for i in range(sr * 10):
        frames += struct.pack("<h", int(1000 * math.sin(2 * math.pi * 440 * i / sr)))
    w.writeframes(bytes(frames))

data = full.read_bytes()
trunc = BASE / "truncated.wav"
trunc.write_bytes(data[: 44 + (len(data) - 44) // 3])

print("full:", probe_duration(full))
print("truncated:", probe_duration(trunc))
print("=> 截断数据可被 probe 识别" if probe_duration(trunc) < 9 else "=> probe 未识别截断")
