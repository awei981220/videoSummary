"""R1/CR-01 复现：续跑时按文件名复用旧分块，不校验计划/时长/签名。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/cr01_stale_chunk.py

预期：slice_calls=0，returned 为旧的 3 个 chunk，而 600s 计划的信任区
[0,600)/[600,1200)/[1200,1800) 与 300s 旧块音频覆盖范围不一致。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

import videosummary.segment.fixed_overlap as fo  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-cr01"
BASE.mkdir(parents=True, exist_ok=True)

audio = BASE / "audio.wav"
audio.write_bytes(b"x" * 100)

chunks = BASE / "chunks"
chunks.mkdir(exist_ok=True)
for old in chunks.glob("*.wav"):
    old.unlink()

# 第一次运行：300s 块，1800s 视频 → 6 个块（这里只造文件名/大小，模拟已有产物）
for i in range(6):
    (chunks / f"chunk_{i:04d}.wav").write_bytes(b"x" * 100)

slice_calls: list[tuple] = []
fo.require_tools = lambda *names: {n: f"<{n}>" for n in names}
fo.subprocess.run = lambda *args, **kwargs: slice_calls.append(args)

# 续跑：没有持久化参数，使用默认 600s/5s 重新 plan
seg = fo.FixedOverlapSegmenter(600, 5)
plans = seg.plan(1800)
paths = seg.materialize(audio, plans, chunks)

print("plans(600s):", [(p.index, p.window_start, p.window_end, p.trust_start, p.trust_end) for p in plans])
print("returned:", [p.name for p in paths])
print("slice_calls:", len(slice_calls))
print("reused sizes:", [p.stat().st_size for p in paths])
print("=> 旧 300s 块被直接复用，未重新切块" if len(slice_calls) == 0 else "=> 发生了重新切块")

for old in chunks.glob("*.wav"):
    old.unlink()
audio.unlink()
