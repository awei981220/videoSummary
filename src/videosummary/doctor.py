"""v2s doctor：环境自检与自愈（docs/DESIGN.md v1.9/v1.10 §4.5、§7.1）。

检测项：Python 解释器（≥3.10）、ffmpeg/ffprobe、yt-dlp（§7.1 检测顺序）、
funasr/torch（选定解释器口径，子进程探测，不在本进程 import）、
摘要模板（包数据可读）、LLM 配置（仅报告；可选/非阻断，DR-M3-09；
不打印 api_key，不做连通性调用）。

解释器口径（DR-M3-03/08）：按 §7.1 顺序解析选定解释器
（VIDEOSUMMARY_PYTHON → ~/.cache/videosummary/venv → 旧 skill venv →
当前解释器）；doctor 的 funasr 项与退出码按选定解释器判定；当前解释器
缺 funasr 而选定解释器具备时，该项记 OK 并附重启命令提示。

退出码：全部就绪 0；有缺失项 2（LLM 未配置不计入缺失）。
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping

from .config import Config, load_config
from .deps import (
    FIXABLE_TOOLS,
    Downloader,
    default_cache_bin,
    fix_tools,
    locate_tool,
)

#: funasr/torch 子进程探测负载（DR-M3-03：真实 import，不用 find_spec 猜）
PROBE_SNIPPET = "import funasr, torch"

FUNASR_BOOTSTRAP_HINT = (
    "引导命令：python -m venv {venv} && {venv_python} -m pip install funasr torch"
)

ProbeFn = Callable[[Path], bool]
LocateFn = Callable[[str], "str | None"]
VersionProbeFn = Callable[[Path], "tuple[int, ...] | None"]


@dataclass
class CheckItem:
    name: str
    ok: bool
    detail: str = ""
    hint: str = ""  # 修复建议
    blocking: bool = True  # LLM 配置为 False（可选/非阻断，DR-M3-09）


@dataclass
class DoctorReport:
    items: list[CheckItem] = field(default_factory=list)
    selected_interpreter: Path | None = None

    @property
    def missing(self) -> list[CheckItem]:
        return [i for i in self.items if i.blocking and not i.ok]

    @property
    def exit_code(self) -> int:
        return 2 if self.missing else 0


# ---- 解释器解析与探测（§7.1，DR-M3-03）----


def venv_python(venv_dir: Path) -> Path:
    """venv 的解释器路径：Windows Scripts/python.exe，其余 bin/python。"""
    if sys.platform.startswith("win"):
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def interpreter_candidates(
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    current: Path | None = None,
) -> list[Path]:
    """§7.1 解释器顺序：VIDEOSUMMARY_PYTHON → 新 venv → 旧 skill venv → 当前。"""
    import os

    env = os.environ if env is None else env
    home = home or Path.home()
    current = current or Path(sys.executable)
    candidates: list[Path] = []
    if value := env.get("VIDEOSUMMARY_PYTHON"):  # 空串视为未设置
        candidates.append(Path(value).expanduser())
    candidates.append(venv_python(home / ".cache" / "videosummary" / "venv"))
    candidates.append(venv_python(home / ".cache" / "video-to-summary" / "venv"))
    candidates.append(current)
    return candidates


def resolve_selected_interpreter(
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    current: Path | None = None,
) -> Path:
    """选定解释器：顺序中第一个存在的候选。"""
    for candidate in interpreter_candidates(env=env, home=home, current=current):
        if candidate.is_file():
            return candidate
    return current or Path(sys.executable)


def interpreter_version(interpreter: Path) -> tuple[int, ...] | None:
    """子进程查询解释器版本，如 (3, 10, 11)；不可执行/输出不可解析返回 None。"""
    try:
        result = subprocess.run(
            [str(interpreter), "-c",
             "import sys; print('.'.join(map(str, sys.version_info[:3])))"],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode != 0:
            return None
        return tuple(int(p) for p in result.stdout.strip().split("."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def probe_funasr(interpreter: Path) -> bool:
    """子进程探测该解释器是否可 import funasr 与 torch（不在本进程 import）。"""
    try:
        result = subprocess.run(
            [str(interpreter), "-c", PROBE_SNIPPET],
            capture_output=True,
            timeout=300,
        )
        return result.returncode == 0
    except OSError:
        return False


def current_has_funasr() -> bool:
    """当前解释器是否具备 funasr/torch（find_spec 元数据查询，不 import）。"""
    return bool(
        importlib.util.find_spec("funasr") and importlib.util.find_spec("torch")
    )


def funasr_bootstrap_command(home: Path | None = None) -> str:
    home = home or Path.home()
    venv = home / ".cache" / "videosummary" / "venv"
    return FUNASR_BOOTSTRAP_HINT.format(venv=venv, venv_python=venv_python(venv))


def restart_command(selected: Path, argv: list[str]) -> str:
    """可执行的重启命令：<选定解释器> -m videosummary.cli <argv>（DR-M3-03）。"""
    return subprocess.list2cmdline(
        [str(selected), "-m", "videosummary.cli", *[str(a) for a in argv]]
    )


def funasr_status(
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    current: Path | None = None,
    probe: ProbeFn | None = None,
    current_has: bool | None = None,
) -> tuple[bool, str, Path]:
    """funasr 就绪判定（doctor 与 run/resume 启动自检共用同一口径）。

    返回 (ok, detail, selected_interpreter)。当前解释器缺 funasr 而选定
    解释器具备时：ok=True，detail 附重启命令提示（DR-M3-08 澄清）。
    current_has 可注入（测试模拟「当前解释器有/无 funasr」两方向）；
    None 时对真实当前解释器做 find_spec 元数据查询。
    """
    probe = probe or probe_funasr
    current = current or Path(sys.executable)
    selected = resolve_selected_interpreter(env=env, home=home, current=current)
    has_now = current_has_funasr() if current_has is None else current_has
    # 当前解释器具备时无需探测（避免每次运行都付出子进程 import funasr/torch 的秒级开销）
    if has_now:
        return True, f"当前解释器可用（选定解释器: {selected}）", selected
    if selected != current and probe(selected):
        return (
            True,
            f"选定解释器具备 funasr/torch: {selected}；当前解释器不具备，"
            f"run/resume 需用重启命令（{restart_command(selected, ['run', '...'])} 形式）",
            selected,
        )
    return (
        False,
        f"选定解释器 {selected} 缺少 funasr/torch（仅转写需要）",
        selected,
    )


# ---- 环境自检 ----


def check_environment(
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    current: Path | None = None,
    locate: LocateFn | None = None,
    probe: ProbeFn | None = None,
    version_probe: VersionProbeFn | None = None,
    config: Config | None = None,
    current_has: bool | None = None,
) -> DoctorReport:
    """逐项检测（§4.5）。locate/probe/version_probe/config/current_has 可注入。"""
    import os

    env = os.environ if env is None else env
    locate = locate or (lambda name: locate_tool(name, env=env))
    report = DoctorReport()

    # 解释器口径：先解析选定解释器（python 项与 funasr 项共用）
    current_p = current or Path(sys.executable)
    selected = resolve_selected_interpreter(env=env, home=home, current=current_p)

    # ① Python 解释器 ≥3.10（当前与选定解释器双口径，CR-M3-04）
    vi = sys.version_info
    py_ok = vi >= (3, 10)
    sel_note = ""
    if selected != current_p:
        sel_vi = (version_probe or interpreter_version)(selected)
        sel_note = (
            f"；选定解释器 {selected}"
            f"（{'.'.join(map(str, sel_vi)) if sel_vi else '版本未知'}）"
        )
        if py_ok and sel_vi is not None and sel_vi < (3, 10):
            py_ok = False
    if py_ok:
        py_hint = ""
    elif vi < (3, 10):
        py_hint = "请使用 Python ≥ 3.10"
    else:
        py_hint = (
            "选定解释器 Python < 3.10：请升级该解释器，或删除 "
            f"{selected} 所在 venv 后重建（见 funasr 引导命令）"
        )
    report.items.append(
        CheckItem(
            "python",
            py_ok,
            f"{sys.executable}（{vi.major}.{vi.minor}.{vi.micro}）{sel_note}",
            py_hint,
        )
    )

    # ② ffmpeg/ffprobe/yt-dlp（§7.1 检测顺序）
    for tool in FIXABLE_TOOLS:
        found = locate(tool)
        report.items.append(
            CheckItem(
                tool,
                found is not None,
                found or "未找到",
                "" if found else "v2s doctor --fix 可自动下载安装",
            )
        )

    # ③ funasr/torch（选定解释器口径）
    ok, detail, selected = funasr_status(
        env=env, home=home, current=current, probe=probe, current_has=current_has
    )
    report.selected_interpreter = selected
    report.items.append(
        CheckItem(
            "funasr/torch",
            ok,
            detail,
            "" if ok else funasr_bootstrap_command(home),
        )
    )

    # ④ 摘要模板（包数据可读）
    try:
        from importlib.resources import files

        prompts = files("videosummary") / "prompts"
        templates_ok = all(
            (prompts / name).is_file() for name in ("map.md.j2", "reduce.md.j2")
        )
        templates_detail = "包数据 map.md.j2 / reduce.md.j2 可读"
    except Exception as exc:
        templates_ok, templates_detail = False, f"包数据读取失败：{exc}"
    report.items.append(
        CheckItem(
            "prompts",
            templates_ok,
            templates_detail,
            "" if templates_ok else "请重新安装 videosummary 包",
        )
    )

    # ⑤ LLM 配置（可选/非阻断：仅报告，不计入缺失，DR-M3-09；不打印 api_key）
    cfg = config or load_config()
    llm_ok = cfg.llm.configured
    report.items.append(
        CheckItem(
            "llm",
            llm_ok,
            f"已配置（model: {cfg.llm.model}）" if llm_ok else "未配置（可选，仅摘要需要）",
            "",
            blocking=False,
        )
    )
    return report


def render_report(report: DoctorReport) -> str:
    """渲染文本报告；hint 随行输出；任何情况下不含 api_key。"""
    lines = []
    for item in report.items:
        mark = "OK" if item.ok else ("缺失" if item.blocking else "未配置（可选）")
        line = f"[{mark}] {item.name}: {item.detail}"
        if item.hint:
            line += f"\n    建议：{item.hint}"
        lines.append(line)
    if report.selected_interpreter is not None:
        lines.append(f"选定解释器: {report.selected_interpreter}")
    if report.missing:
        names = "、".join(i.name for i in report.missing)
        lines.append(f"缺失项: {names}（v2s doctor --fix 可修复工具类缺失）")
    return "\n".join(lines)


def doctor(
    fix: bool = False,
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    current: Path | None = None,
    locate: LocateFn | None = None,
    probe: ProbeFn | None = None,
    version_probe: VersionProbeFn | None = None,
    config: Config | None = None,
    current_has: bool | None = None,
    downloader: Downloader | None = None,
    on_event: Callable[[str], None] = print,
) -> int:
    """doctor 主流程：自检（可选 --fix 自愈后复检），返回退出码 0/2。"""
    import os

    env = os.environ if env is None else env
    report = check_environment(
        env=env, home=home, current=current, locate=locate, probe=probe,
        version_probe=version_probe, config=config, current_has=current_has,
    )
    on_event(render_report(report))
    if fix and report.missing:
        fixable = [i.name for i in report.missing if i.name in FIXABLE_TOOLS]
        if fixable:
            from .deps import ToolFixError

            try:
                fixed = fix_tools(
                    fixable,
                    dest_bin=default_cache_bin(env),
                    downloader=downloader,
                    on_event=on_event,
                )
                on_event(f"--fix 完成：{', '.join(fixed)}")
            except ToolFixError as exc:
                # 离线/校验失败：报告制品、URL、原因与手动指引，退出码 2（§4.5）
                on_event(str(exc))
                return 2
        non_fixable = [i.name for i in report.missing if i.name not in FIXABLE_TOOLS]
        for name in non_fixable:
            item = next(i for i in report.missing if i.name == name)
            on_event(f"{name} 不可自动修复：{item.hint or item.detail}")
        # 复检（funasr 不自动安装，可能仍缺失；LLM 可选不计入）
        report = check_environment(
            env=env, home=home, current=current, locate=locate, probe=probe,
            version_probe=version_probe, config=config, current_has=current_has,
        )
        on_event("—— 复检 ——")
        on_event(render_report(report))
    return report.exit_code
