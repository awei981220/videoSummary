"""R1/CR-04 复现：ASR 无 sentence_info 时整块文本被信任区过滤丢弃。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/cr04_fallback_drop.py

预期：merge 结果为空，文本被丢弃。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

from videosummary.asr.funasr_local import FunAsrLocalBackend  # noqa: E402
from videosummary.models import ChunkResult  # noqa: E402
from videosummary.segment.fixed_overlap import FixedOverlapSegmenter  # noqa: E402

result = FunAsrLocalBackend._normalize(
    {"text": "没有句级时间戳的整块文本"}, 10.0
)
print("fallback segments:", result.segments)

seg = FixedOverlapSegmenter(600, 5)
plans = seg.plan(1200)
chunk0 = ChunkResult(text="", segments=[])
chunk1 = ChunkResult(text=result.text, segments=result.segments)
merged = seg.merge(plans, [chunk0, chunk1])

print("chunk1 window_start:", plans[1].window_start, "trust_start:", plans[1].trust_start)
print("merged:", merged)
print("text dropped:", all("没有句级时间戳" not in s.text for s in merged))
