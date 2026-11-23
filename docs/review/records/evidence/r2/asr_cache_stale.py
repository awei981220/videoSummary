"""R2/CR 复现：ASR 缓存只按块文件名 + 签名命中，不校验块内容。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/r2/asr_cache_stale.py

预期：返回缓存中的 OLD 文本，且没有加载 FunASR 模型；说明块被重切后
只要文件名和签名不变，旧转写仍会被复用。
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

from videosummary.asr.funasr_local import FunAsrLocalBackend  # noqa: E402
from videosummary.models import ChunkResult  # noqa: E402
from videosummary.segment.fixed_overlap import FixedOverlapSegmenter  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-asr"
ASR = BASE / "asr"
ASR.mkdir(parents=True, exist_ok=True)

seg = FixedOverlapSegmenter(600, 5)
plan = seg.plan(100.0)[0]
chunk = BASE / plan.name
chunk.write_bytes(b"new audio bytes")  # 假设这是重切后的块

backend = FunAsrLocalBackend(segmenter_signature=seg.signature())
signature = backend._signature(None, None)
(ASR / f"{chunk.stem}.json").write_text(
    json.dumps(
        ChunkResult(
            text="OLD TRANSCRIPT FROM PREVIOUS AUDIO",
            segments=[],
            cache_signature=signature,
        ).to_dict(),
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)

result = backend.transcribe([(plan, chunk)], ASR)
print("cache file:", ASR / f"{chunk.stem}.json")
print("transcribe text:", result[0].text)
print("=> 块内容变化但缓存未失效，旧转写被复用" if result[0].text.startswith("OLD") else "=> 已重新识别")
