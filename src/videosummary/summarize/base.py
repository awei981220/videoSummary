"""摘要器接口。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import Segment


class Summarizer(Protocol):
    """把逐字稿变成结构化摘要。实现：openai_compat（M2）。"""

    def summarize(self, segments: list[Segment], *, title: str = "") -> str:
        """返回 Markdown 摘要文本。"""
        ...
