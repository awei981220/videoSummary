"""CLI 入口：videosummary / v2s。

    v2s run <URL或本地文件> -o ./out     # 端到端：转写 + 摘要
    v2s run <输入> -o ./out --no-summary  # 只转写
    v2s resume ./out                      # 断点续跑 / LLM 配好后补摘要
    v2s doctor [--fix]                    # 环境自检 / 自愈（M3）
    v2s serve                             # 启动本地 Web 服务（M4）

退出码（docs/DESIGN.md §4.5）：0 成功；1 一般运行错误（任务 failed）；
2 环境缺失（自检失败，未创建/未改动任务）。
"""

from __future__ import annotations

from pathlib import Path

import typer

from .deps import EnvironmentMissingError
from .doctor import doctor as run_doctor
from .models import JobStage
from .pipeline import run_pipeline
from .storage.jobs import Job

app = typer.Typer(help="把视频 URL / 本地媒体变成带时间戳的逐字稿和结构化摘要")


def _print_event(stage: JobStage, message: str) -> None:
    label = {
        JobStage.DOWNLOADING: "下载/读取",
        JobStage.NORMALIZING: "音频归一化",
        JobStage.SEGMENTING: "分块",
        JobStage.TRANSCRIBING: "语音识别",
        JobStage.SUMMARIZING: "摘要",
        JobStage.DONE: "完成",
    }.get(stage, stage.value)
    typer.echo(f"[{label}] {message}")


def _guarded(source: str, output: Path, **kwargs) -> Path:
    """环境缺失 → 退出码 2（§4.5）；其余异常沿用默认（退出码 1）。"""
    try:
        return run_pipeline(source, output, on_event=_print_event, **kwargs)
    except EnvironmentMissingError as exc:
        for line in exc.lines:
            typer.echo(line, err=True)
        raise typer.Exit(code=2) from exc


@app.command()
def run(
    source: str = typer.Argument(..., help="视频 URL 或本地音视频文件路径"),
    output: Path = typer.Option(..., "-o", "--output", help="输出目录"),
    language: str | None = typer.Option(None, help="语言代码（zh/en/...），缺省自动检测"),
    hotwords: str | None = typer.Option(None, help="热词，逗号分隔"),
    chunk_seconds: int = typer.Option(600, help="分块长度（秒）"),
    overlap: int = typer.Option(5, help="重叠带宽度（秒），消除边界识别损伤"),
    no_summary: bool = typer.Option(False, "--no-summary", help="只转写，不摘要"),
) -> None:
    words = [w.strip() for w in hotwords.split(",") if w.strip()] if hotwords else None
    txt = _guarded(
        source,
        output,
        language=language,
        hotwords=words,
        chunk_seconds=chunk_seconds,
        overlap_seconds=overlap,
        summarize=not no_summary,
    )
    typer.echo(f"逐字稿: {txt}")


@app.command()
def resume(output: Path = typer.Argument(..., help="已有任务的输出目录")) -> None:
    job = Job.load_existing(output.expanduser().resolve())
    data = job.read()
    params = data.get("params") or {}
    typer.echo(f"续跑任务: {data['source']}")
    txt = _guarded(
        data["source"],
        output,
        language=params.get("language"),
        hotwords=params.get("hotwords"),
        chunk_seconds=params.get("chunk_seconds", 600),
        overlap_seconds=params.get("overlap_seconds", 5),
        summarize=params.get("summarize", True),
    )
    typer.echo(f"逐字稿: {txt}")


@app.command()
def doctor(
    fix: bool = typer.Option(False, "--fix", help="自动下载修复缺失的 ffmpeg/ffprobe/yt-dlp"),
) -> None:
    """环境自检：逐项报告 OK/缺失；--fix 下载修复工具类缺失（funasr 仅给引导命令）。"""
    code = run_doctor(fix=fix, on_event=typer.echo)
    raise typer.Exit(code=code)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="监听地址（仅接受回环：127.0.0.1/localhost/::1）"),
    port: int = typer.Option(8321, help="监听端口"),
    jobs_root: Path | None = typer.Option(None, "--jobs-root", help="jobs 根目录（默认 ~/.videosummary/jobs/）"),
) -> None:
    """启动本地 Web 服务（M4）：REST + SSE 进度推送 + 无构建页面。"""
    from .web import create_app, default_jobs_root, validate_loopback_host

    try:
        validate_loopback_host(host)  # DR-M4-01：无认证，拒绝非回环监听
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    import uvicorn

    root = jobs_root or default_jobs_root()
    typer.echo(f"jobs 根: {root}")
    typer.echo(f"打开 http://{host}:{port}")
    uvicorn.run(create_app(jobs_root=root), host=host, port=port)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
