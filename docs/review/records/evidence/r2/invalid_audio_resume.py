"""R2/CR 复现：audio.wav 损坏时，resume 直接失败而不是重做归一化。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/r2/invalid_audio_resume.py

预期：job.json 最终为 failed，错误来自 ffprobe/音频探测；没有进入
NORMALIZING 重新生成 audio.wav。这违反 §4.1.1“失效阶段及其下游重跑”。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

from videosummary.pipeline import run_pipeline  # noqa: E402
from videosummary.storage.jobs import Job  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-invalid-audio"
OUT = BASE / "out"
OUT.mkdir(parents=True, exist_ok=True)

source = BASE / "source.mp4"
source.write_bytes(b"dummy media bytes")
(OUT / "audio.wav").write_bytes(b"not a wav file")

Job.create(
    OUT,
    str(source),
    {
        "chunk_seconds": 600,
        "overlap_seconds": 5,
        "language": None,
        "hotwords": None,
        "summarize": True,
    },
)

try:
    run_pipeline(str(source), OUT)
except Exception as exc:  # noqa: BLE001
    print("pipeline raised:", type(exc).__name__, str(exc)[:160])
else:
    print("pipeline returned unexpectedly")

job = Job.load_existing(OUT)
print("job stage:", job.read().get("stage"))
print("job error:", str(job.read().get("error"))[:200])
print("audio.wav still corrupt:", (OUT / "audio.wav").read_bytes()[:12])
