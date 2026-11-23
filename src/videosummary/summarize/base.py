"""摘要器接口（docs/DESIGN.md §4.3，v1.5 契约）。"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import Segment


class Summarizer(Protocol):
    """把逐字稿变成六段式结构化摘要。实现：openai_compat（M2）。

    契约（DESIGN.md §4.3 / §4.1.1 规则 5）：
    - summarize() 幂等、可中断续跑（片级 partial 缓存）；
    - signature() 即 summary_key 的摘要侧字段（backend / model / language /
      切片参数 / map 与 reduce 模板哈希 / max_tokens）。
    """

    def summarize(
        self, segments: list[Segment], work_dir: Path, *, title: str | None = None
    ) -> Path:
        """切片 → map（片级并行，带 partial 缓存）→ reduce → 原子写出
        ``work_dir/summary.md`` 并返回其路径。"""
        ...

    def signature(self) -> dict:
        """摘要器签名（summary_key 摘要侧字段）。"""
        ...
