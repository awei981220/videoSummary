"""yt-dlp 下载器：把网页 URL 变成本地媒体文件。

关键参数：
- --no-playlist：只下单个视频，列表链接不展开（护栏）
- --print after_move:filepath：让 yt-dlp 自己报最终文件名（合并后扩展名会变）
- -f bv*+ba/b：声明式流选择 DSL，最优视频+音频，不行则退而求其次

续跑安全（CR-08）：.part/.ytdl 等临时文件不视为产物；复用前做可读性
校验（ffprobe 可探测时长），校验失败删除重下。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..audio.ffmpeg import probe_ok
from ..deps import require_tools

#: 下载中断遗留的临时后缀，永远不当成媒体产物
_TEMP_SUFFIXES = {".part", ".ytdl", ".tmp", ".temp"}


def _is_media_file(p: Path) -> bool:
    return p.suffix.lower() not in _TEMP_SUFFIXES and not p.name.endswith(".json")


def find_downloaded_media(source_dir: Path) -> Path | None:
    """在 source 目录找已下载的媒体文件（排除临时文件），找不到返回 None。"""
    if not source_dir.is_dir():
        return None
    candidates = [p for p in sorted(source_dir.glob("source.*")) if _is_media_file(p)]
    return candidates[0].resolve() if candidates else None


def read_source_info(source_dir: Path, source: str) -> dict:
    metadata_path = source_dir / "source.info.json"
    if metadata_path.exists():
        try:
            return json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {"webpage_url": source}


class YtDlpIngester:
    def fetch(self, source: str, source_dir: Path) -> tuple[Path, dict]:
        ytdlp = require_tools("yt-dlp")["yt-dlp"]
        source_dir.mkdir(parents=True, exist_ok=True)

        existing = find_downloaded_media(source_dir)
        if existing is not None:
            if probe_ok(existing):
                return existing, read_source_info(source_dir, source)
            existing.unlink()  # 损坏/不完整产物：删除重下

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
            found = find_downloaded_media(source_dir)
            candidates = [found] if found else []
        if not candidates:
            raise RuntimeError("yt-dlp 完成但未找到下载的媒体文件")
        media = candidates[-1].resolve()
        if not probe_ok(media):
            raise RuntimeError(f"下载产物不可读（ffprobe 无法探测时长）: {media}")
        return media, read_source_info(source_dir, source)
