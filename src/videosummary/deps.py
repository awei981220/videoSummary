"""外部工具定位与自愈下载（docs/DESIGN.md §4.5 / §7.1）。

检测顺序（§7.1）：工具环境变量（VIDEOSUMMARY_FFMPEG / VIDEOSUMMARY_FFPROBE /
VIDEOSUMMARY_YTDLP，空串视为未设置）→ PATH → ~/.cache/videosummary/bin
（VIDEOSUMMARY_CACHE 可改道）→ ~/.cache/video-to-summary/bin（旧 skill 缓存）。

--fix 下载契约（v1.9，DR-M3-02/06）：制品清单 tools_manifest.toml（随包
package data），按平台给出 {url, version, sha256, size, archive_member?}；
下载到临时文件 → 校验 sha256/size → 提取目标二进制 → os.replace 落盘；
失败清理临时文件、不覆盖已有可用工具；幂等（已存在目标跳过）。
注意：幂等跳过只看「目标文件存在」，不校验其可用性/版本/校验和；
若缓存中的工具损坏，请手动删除对应文件后重跑 v2s doctor --fix。
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Callable, Mapping

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # Python 3.10 回退
    import tomli as tomllib

#: 工具名 → 环境变量名（§7.1，DR-M3-05）
TOOL_ENV_VARS = {
    "ffmpeg": "VIDEOSUMMARY_FFMPEG",
    "ffprobe": "VIDEOSUMMARY_FFPROBE",
    "yt-dlp": "VIDEOSUMMARY_YTDLP",
}

#: doctor --fix 可自愈的工具（funasr/torch 不在内：2GB，仅打印 venv 引导命令）
FIXABLE_TOOLS = ("ffmpeg", "ffprobe", "yt-dlp")


class EnvironmentMissingError(RuntimeError):
    """环境缺失（退出码 2）：run/resume 启动自检失败，不创建/不改动任务产物。"""

    def __init__(self, lines: list[str]):
        self.lines = lines
        super().__init__("\n".join(lines))


class ToolFixError(RuntimeError):
    """--fix 下载/校验失败：已清理临时文件，未覆盖已有工具。"""


def default_cache_bin(env: Mapping[str, str] | None = None) -> Path:
    """便携工具缓存目录：VIDEOSUMMARY_CACHE 改道，缺省 ~/.cache/videosummary/bin。"""
    env = os.environ if env is None else env
    if cache := env.get("VIDEOSUMMARY_CACHE"):
        return Path(cache).expanduser() / "bin"
    return Path.home() / ".cache" / "videosummary" / "bin"


def default_old_bin() -> Path:
    """旧 skill 时代的便携缓存（兼容复用，§7.1）。"""
    return Path.home() / ".cache" / "video-to-summary" / "bin"


def locate_tool(
    name: str,
    *,
    env: Mapping[str, str] | None = None,
    cache_bin: Path | None = None,
    old_bin: Path | None = None,
) -> str | None:
    """按 §7.1 顺序定位工具，返回可执行路径或 None。

    env 为 None 时用进程环境；测试可注入映射避免改动全局环境。
    """
    env = os.environ if env is None else env
    # ① 工具环境变量（空串视为未设置）
    var = TOOL_ENV_VARS.get(name)
    if var:
        value = env.get(var)
        if value:
            candidate = Path(value).expanduser()
            if candidate.is_file():
                return str(candidate)
    # ② PATH
    found = shutil.which(name, path=env.get("PATH"))
    if found:
        return found
    # ③ 便携缓存 → ④ 旧 skill 缓存
    directories = [
        cache_bin if cache_bin is not None else default_cache_bin(env),
        old_bin if old_bin is not None else default_old_bin(),
    ]
    suffixes = (".exe", "") if os.name == "nt" else ("", ".exe")
    for directory in directories:
        for suffix in suffixes:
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
            + "（请先运行 v2s doctor --fix，或将工具加入 PATH）"
        )
    return resolved


# ---- 制品清单与 --fix 下载（DR-M3-02/06）----

Downloader = Callable[[str, Path], None]  # (url, 临时文件) -> None；测试注入 fake


def platform_key() -> str:
    """manifest 的平台键：windows-amd64 / macos-arm64 / linux-amd64 …"""
    import platform as _pf

    if sys.platform.startswith("win"):
        system = "windows"
    elif sys.platform == "darwin":
        system = "macos"
    else:
        system = "linux"
    machine = _pf.machine().lower()
    arch = {"amd64": "amd64", "x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(
        machine, machine or "unknown"
    )
    return f"{system}-{arch}"


def load_manifest() -> dict:
    """读取随包制品清单 tools_manifest.toml（package data，DR-M3-02）。"""
    path = Path(__file__).resolve().parent / "tools_manifest.toml"
    if not path.is_file():
        # 安装态兜底：importlib.resources（zipimport 等非文件系统布局）
        from importlib.resources import files

        text = (files("videosummary") / "tools_manifest.toml").read_text(encoding="utf-8")
        return tomllib.loads(text)
    return tomllib.loads(path.read_text(encoding="utf-8"))


def default_downloader(url: str, dest: Path) -> None:
    """真实下载（httpx 流式）；测试注入 fake downloader 替代。"""
    import httpx

    with httpx.stream("GET", url, follow_redirects=True, timeout=120) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_bytes(1 << 20):
                f.write(chunk)


def _verify_artifact(path: Path, entry: dict, tool: str) -> None:
    """校验下载制品的 size 与 sha256（DR-M3-02：不匹配即失败，不留半写产物）。"""
    size = path.stat().st_size
    if "size" in entry and size != int(entry["size"]):
        raise ToolFixError(
            f"{tool_hint(entry)} 下载大小不符：期望 {entry['size']}，实际 {size}"
        )
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != str(entry["sha256"]).lower():
        raise ToolFixError(f"{tool_hint(entry)} sha256 校验失败：{h.hexdigest()}")


def tool_hint(entry: dict) -> str:
    return str(entry.get("_tool", "tool"))


def _extract_binary(archive: Path, entry: dict, tool: str) -> bytes:
    """从制品中取出目标二进制：有 archive_member 则解压 zip 成员，否则整体即二进制。"""
    member = entry.get("archive_member")
    if not member:
        return archive.read_bytes()
    with zipfile.ZipFile(archive) as zf:
        return zf.read(member)


def fix_tools(
    missing: list[str],
    *,
    dest_bin: Path,
    platform: str | None = None,
    manifest: dict | None = None,
    downloader: Downloader | None = None,
    chmod_fn: Callable[[Path, int], None] | None = None,
    on_event: Callable[[str], None] = print,
) -> list[str]:
    """下载并安装缺失工具到 dest_bin，返回成功安装的工具名列表。

    契约（§4.5）：临时文件 + sha256/size 校验 + os.replace；失败清理、不覆盖
    已有可用工具、幂等（目标已存在跳过）；同 url 制品一次下载多处提取。
    POSIX 平台落盘前补可执行位 0o755（write_bytes 不带 exec 位）；
    chmod_fn 可注入（Windows stat 无 exec 位，测试用 recording fake 断言）。
    任一工具失败抛 ToolFixError（已成功安装的保留）。
    """
    platform = platform or platform_key()
    manifest = load_manifest() if manifest is None else manifest
    downloader = downloader or default_downloader
    chmod_fn = chmod_fn or os.chmod
    dest_bin.mkdir(parents=True, exist_ok=True)

    suffix = ".exe" if platform.startswith("windows") else ""
    # 同 URL 合并下载（ffmpeg/ffprobe 同一 zip）
    plan: dict[str, list[tuple[str, dict]]] = {}
    for tool in missing:
        if tool not in FIXABLE_TOOLS:
            continue
        target = dest_bin / f"{tool}{suffix}"
        if target.is_file():
            on_event(f"{tool} 已存在，跳过（幂等）")
            continue
        entry = dict((manifest.get(platform) or {}).get(tool) or {})
        if not entry:
            raise ToolFixError(f"manifest 无 {platform}/{tool} 条目，请手动安装 {tool}")
        entry["_tool"] = tool
        plan.setdefault(str(entry["url"]), []).append((tool, entry))

    fixed: list[str] = []
    for url, items in plan.items():
        tmp = dest_bin / f".download-{abs(hash(url)) & 0xFFFFFFFF:x}.tmp"
        staged: Path | None = None
        try:
            on_event(f"下载 {url}")
            downloader(url, tmp)
            for tool, entry in items:
                _verify_artifact(tmp, entry, tool)
                data = _extract_binary(tmp, entry, tool)
                target = dest_bin / f"{tool}{suffix}"
                staged = target.with_name(target.name + ".tmp")
                staged.write_bytes(data)
                if not platform.startswith("windows"):
                    chmod_fn(staged, 0o755)  # POSIX：落盘需可执行位
                os.replace(staged, target)  # 原子落盘
                staged = None
                fixed.append(tool)
                on_event(f"{tool} {entry.get('version', '')} 安装完成 → {target}")
        except Exception as exc:
            raise ToolFixError(
                f"修复失败：{url}\n原因：{exc}\n"
                "可手动下载上述制品并放入便携缓存目录后重试。"
            ) from exc
        finally:
            tmp.unlink(missing_ok=True)  # 失败/成功都清理临时文件
            if staged is not None:
                staged.unlink(missing_ok=True)
    return fixed
