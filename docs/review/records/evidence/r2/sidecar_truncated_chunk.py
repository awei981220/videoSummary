"""R2/CR 复现：截断的 chunk 文件仍会被 sidecar 校验判为有效。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/r2/sidecar_truncated_chunk.py

预期：sidecar_matches=True —— 校验只看 chunk 大小与 sidecar 的源音频时长，
没有校验块自身时长/可解码性，因此截断块会被复用。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

from videosummary.segment.fixed_overlap import FixedOverlapSegmenter  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-sidecar"
BASE.mkdir(parents=True, exist_ok=True)

seg = FixedOverlapSegmenter(600, 5)
plan = seg.plan(100.0)[0]
chunk = BASE / plan.name
chunk.write_bytes(b"\x00" * 100)  # 不是可解码音频，但 > 44 字节

(BASE / f"{chunk.stem}.json").write_text(
    json.dumps(
        {
            "segmenter": seg.signature(),
            "window_start": plan.window_start,
            "window_end": plan.window_end,
            "audio_duration": 100.0,
        }
    ),
    encoding="utf-8",
)

print("chunk size:", chunk.stat().st_size)
print("sidecar_matches:", seg.sidecar_matches(BASE, plan, 100.0))
print("=> 截断/损坏块被当作有效产物复用" if seg.sidecar_matches(BASE, plan, 100.0) else "=> 已拒绝")
