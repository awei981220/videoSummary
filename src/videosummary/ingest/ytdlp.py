"""yt-dlp 下载器：把网页 URL 变成本地媒体文件。

关键参数：
- --no-playlist：只下单个视频，列表链接不展开（护栏）
- --print after_move:filepath：让 yt-dlp 自己报最终文件名（合并后扩展名会变）
- -f bv*+ba/b：声明式流选择 DSL，最优视频+音频，不行则退而求其次
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..deps import require_tools


class YtDlpIngester:
    def fetch(self, source: str, source_dir: Path) -> tuple[Path, dict]:
        ytdlp = require_tools("yt-dlp")["yt-dlp"]
        source_dir.mkdir(parents=True, exist_ok=True)
        metadata_path = source_dir / "source.info.json"

        existing = [p for p in source_dir.glob("source.*") if p.suffix != ".json"]
        if existing:
            media = existing[0].resolve()
        else:
            template = str(source_dir / "source.%(ext)s")
            result = subprocess.run(
                [
                    ytdlp, "--no-playlist", "--write-info-json",
                    "--print", "after_move:filepath",
                    "-f", "bv*+ba/b", "--merge-output-format", "mp4",
                    "-o", template, source,
                ],
                check=True, text=True, capture_output=True,
                encoding="utf-8", errors="replace",
            )
            candidates = [Path(line) for line in result.stdout.splitlines() if Path(line).exists()]
            if not candidates:
                candidates = [p for p in source_dir.glob("source.*") if p.suffix != ".json"]
            if not candidates:
                raise RuntimeError("yt-dlp 完成但未找到下载的媒体文件")
            media = candidates[-1].resolve()

        info = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {"webpage_url": source}
        return media, info
