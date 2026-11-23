"""本地文件接入：直接校验并返回路径。"""

from __future__ import annotations

from pathlib import Path


class LocalFileIngester:
    def fetch(self, source: str, source_dir: Path) -> tuple[Path, dict]:
        media = Path(source).expanduser().resolve()
        if not media.is_file():
            raise FileNotFoundError(f"输入文件不存在: {media}")
        return media, {"title": media.stem}
