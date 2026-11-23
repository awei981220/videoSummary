"""输入接入层接口。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class Ingester(Protocol):
    """把输入（URL / 本地文件）变成一个本地媒体文件 + 元数据。"""

    def fetch(self, source: str, source_dir: Path) -> tuple[Path, dict]:
        """返回 (媒体文件路径, 元数据 dict)。幂等：已下载的不重复下载。"""
        ...


def is_url(value: str) -> bool:
    from urllib.parse import urlparse

    return urlparse(value).scheme.lower() in {"http", "https"}
