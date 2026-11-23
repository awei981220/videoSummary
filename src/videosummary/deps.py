"""外部命令行工具定位：PATH 优先，其次便携缓存目录。

MVP 阶段复用 skill 已验证的便携缓存（~/.cache/video-to-summary/bin）；
M3 将产品化为 videoSummary 自己的 bootstrap（~/.videosummary/bin）。
"""

from __future__ import annotations

import shutil
from pathlib import Path

# 便携工具搜索目录，按优先级排列
_PORTABLE_DIRS = [
    Path.home() / ".cache" / "videosummary" / "bin",
    Path.home() / ".cache" / "video-to-summary" / "bin",  # skill 时代的缓存，复用
]


def locate_tool(name: str) -> str | None:
    """在 PATH 和便携缓存目录中查找工具，返回可执行路径或 None。"""
    found = shutil.which(name)
    if found:
        return found
    for directory in _PORTABLE_DIRS:
        for suffix in (".exe", "") if name and directory else ("",):
            candidate = directory / f"{name}{suffix}"
            if candidate.is_file():
                return str(candidate)
    return None


def require_tools(*names: str) -> dict[str, str]:
    """定位全部工具，缺失时报错并列出清单。返回 {名字: 路径}。"""
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for name in names:
        path = locate_tool(name)
        if path is None:
            missing.append(name)
        else:
            resolved[name] = path
    if missing:
        raise RuntimeError(
            "缺少外部工具: " + ", ".join(missing)
            + "（请先运行环境引导，或将 ffmpeg/yt-dlp 加入 PATH）"
        )
    return resolved
