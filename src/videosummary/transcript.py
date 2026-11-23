"""逐字稿写出：transcript.txt（人读）+ transcript.json（程序用）。统一 UTF-8。"""

from __future__ import annotations

import json
from pathlib import Path

from .models import Segment


def _fmt_time(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // 3600:02d}:{(whole % 3600) // 60:02d}:{whole % 60:02d}"


def write_transcript(output: Path, segments: list[Segment], metadata: dict) -> tuple[Path, Path]:
    lines = [f"[{_fmt_time(s.start)}] {s.text.strip()}" for s in segments]
    txt_path = output / "transcript.txt"
    txt_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")

    payload = {
        "metadata": metadata,
        "segments": [s.to_dict() for s in segments],
        "text": " ".join(s.text.strip() for s in segments).strip(),
    }
    json_path = output / "transcript.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return txt_path, json_path
