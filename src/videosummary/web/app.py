"""FastAPI 应用：REST + SSE + 无构建静态页（docs/DESIGN.md §4.6，v1.12）。

安全边界（DR-M4-01/05/06/07）：
- `--host` 仅接受回环地址（validate_loopback_host），服务无认证；
- POST /api/jobs 的 source 仅接受 http/https URL（本地文件走 CLI）；
- {id} 路由正则校验 + resolve 路径包含双保险；
- 静态页只用 textContent 渲染不可信文本（见 static/index.html）。

注入缝：create_app(runner=, jobs_root=, config=, id_fn=)；测试经 ASGI
测试客户端，不监听真实端口。
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import queue
import re
import secrets
import string
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field, StrictBool

from ..config import Config, load_config
from ..models import JobStage
from ..storage.jobs import PARAM_KEYS, Job
from .runner import JobRunner, format_sse


class JobCreateIn(BaseModel):
    """POST /api/jobs 请求体（CR-M4-03：类型/范围校验，非法 → 422）。"""

    source: str
    chunk_seconds: int | None = Field(default=None, gt=0)
    overlap_seconds: int | None = Field(default=None, ge=0)
    language: str | None = None
    hotwords: list[str] | None = None
    summarize: StrictBool | None = None

#: job_id 规格（§4.6）：<yyyymmdd-hhmmss>-<随机4位小写字母数字>（DR-M4-06）
JOB_ID_RE = re.compile(r"^\d{8}-\d{6}-[a-z0-9]{4}$")
_ID_ALPHABET = string.ascii_lowercase + string.digits

_NON_TERMINAL = ("queued", "downloading", "normalizing", "segmenting", "transcribing", "summarizing")


def default_jobs_root() -> Path:
    """§4.1：Web 服务固定 jobs 根（默认 ~/.videosummary/jobs/）。"""
    return Path.home() / ".videosummary" / "jobs"


def validate_loopback_host(host: str) -> None:
    """DR-M4-01：--host 仅接受回环地址；非回环拒绝启动（路由到退出码 1）。"""
    if host == "localhost":
        return
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        raise ValueError(
            f"无法解析的 host: {host}（仅接受 127.0.0.1 / localhost / ::1）"
        ) from None
    if not ip.is_loopback:
        raise ValueError(
            f"拒绝非回环监听地址: {host}（服务无认证，仅允许 127.0.0.1 / localhost / ::1）"
        )


def default_id_fn() -> str:
    suffix = "".join(secrets.choice(_ID_ALPHABET) for _ in range(4))
    return datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + suffix


def summary_valid_for_resume(d: Path, cfg: Config) -> bool:
    """done 任务的 summary.md 有效性（CR-M4-01）：存在 + 六段完整 + summary_key 一致。

    复用 M2 的 OpenAICompatSummarizer.summary_valid 判定；transcript.json 缺失/
    损坏等无法校验的情形一律视为失效（交由 pipeline 重建裁决）。
    """
    from ..models import Segment
    from ..summarize.openai_compat import OpenAICompatSummarizer

    if not (d / "summary.md").is_file():
        return False
    try:
        transcript = json.loads((d / "transcript.json").read_text(encoding="utf-8"))
        segments = [Segment(**s) for s in transcript.get("segments", [])]
        return bool(OpenAICompatSummarizer(cfg.llm).summary_valid(d, segments))
    except Exception:
        return False


def recover_interrupted(jobs_root: Path) -> list[str]:
    """重启恢复（§4.6）：非终态任务标记 failed「服务重启中断」，不自动重跑。"""
    recovered = []
    if not jobs_root.is_dir():
        return recovered
    for d in jobs_root.iterdir():
        if not d.is_dir() or not (d / "job.json").is_file():
            continue
        try:
            job = Job.load_existing(d)
            stage = job.read().get("stage")
        except Exception:
            continue  # 损坏的 job.json 不阻断启动
        if stage in _NON_TERMINAL:
            job.set_stage(JobStage.FAILED, error="服务重启中断，可 resume")
            recovered.append(d.name)
    return recovered


def create_app(
    *,
    runner: JobRunner | None = None,
    jobs_root: Path | None = None,
    config: Config | None = None,
    id_fn: Callable[[], str] | None = None,
) -> FastAPI:
    jobs_root = Path(jobs_root) if jobs_root is not None else default_jobs_root()
    jobs_root.mkdir(parents=True, exist_ok=True)
    runner = runner or JobRunner(jobs_root)
    cfg = config or load_config()
    id_fn = id_fn or default_id_fn

    app = FastAPI(title="videoSummary")
    recover_interrupted(jobs_root)

    def job_dir_or_404(job_id: str) -> Path:
        # DR-M4-06：正则 + 路径包含双保险；不匹配一律 404（不暴露存在性差异）
        if not JOB_ID_RE.match(job_id):
            raise HTTPException(404, "任务不存在")
        d = (jobs_root / job_id).resolve()
        if jobs_root.resolve() not in d.parents or not (d / "job.json").is_file():
            raise HTTPException(404, "任务不存在")
        return d

    def snapshot_payload(data: dict[str, Any]) -> dict[str, Any]:
        return {
            "job_id": data.get("id"),
            "stage": data.get("stage"),
            "progress": data.get("progress"),
            "detail": "",
            "error": data.get("error"),
        }

    # ---- 静态页 ----

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (Path(__file__).resolve().parent / "static" / "index.html").read_text(
            encoding="utf-8"
        )

    # ---- REST ----

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        items = []
        for d in jobs_root.iterdir():
            if not d.is_dir() or not (d / "job.json").is_file():
                continue
            try:
                data = Job.load_existing(d).read()
            except Exception:
                continue
            items.append({
                "id": data.get("id"),
                "source": data.get("source"),
                "stage": data.get("stage"),
                "progress": data.get("progress"),
                "created_at": data.get("created_at"),
                "updated_at": data.get("updated_at"),
            })
        items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return items

    @app.post("/api/jobs", status_code=201)
    def create_job(body: JobCreateIn) -> dict[str, Any]:
        source = body.source.strip()
        # DR-M4-05：Web 面 URL-only；本地文件请用 CLI v2s run
        if not re.match(r"^https?://", source):
            raise HTTPException(400, "source 仅接受 http/https URL；本地文件请使用 CLI：v2s run <文件> -o <目录>")
        params = {
            k: v for k, v in body.model_dump(exclude={"source"}).items()
            if k in PARAM_KEYS and v is not None
        }
        params.setdefault("summarize", True)
        for _ in range(10):  # job_id 冲突自动重试
            job_id = id_fn()
            if not JOB_ID_RE.match(job_id):
                continue
            d = jobs_root / job_id
            if not d.exists():
                break
        else:
            raise HTTPException(500, "job_id 分配失败")
        Job.create(d, source, params)
        runner.enqueue(job_id)
        return Job.load_existing(d).read()

    @app.get("/api/jobs/{job_id}")
    def job_detail(job_id: str) -> dict[str, Any]:
        d = job_dir_or_404(job_id)
        data = Job.load_existing(d).read()
        data["artifacts"] = {
            "transcript": (d / "transcript.txt").is_file(),
            "summary": (d / "summary.md").is_file(),
            # CR-M4-04：有效性判定（存在 + 六段 + summary_key），供 UI「补摘要」入口使用
            "summary_valid": summary_valid_for_resume(d, cfg),
        }
        return data

    @app.post("/api/jobs/{job_id}/resume")
    def resume_job(job_id: str) -> dict[str, Any]:
        d = job_dir_or_404(job_id)
        data = Job.load_existing(d).read()
        stage = data.get("stage")
        params = data.get("params") or {}
        if runner.is_active(job_id):
            raise HTTPException(409, "任务正在队列或运行中")
        if stage == "done":
            summarize = params.get("summarize", True)
            # CR-M4-01：不仅看存在性——存在但失效（六段/ summary_key 不符）同样可补
            if not summarize or summary_valid_for_resume(d, cfg):
                return {"status": "no-op", "detail": "任务已完成，产物齐全"}
            # DR-M4-03/09：done + summarize=true + summary 缺失/失效 → 补摘要；LLM 未配置明确拒绝
            if not cfg.llm.configured:
                raise HTTPException(409, "未配置 LLM，无法补摘要（请在 ~/.videosummary/config.toml 配置后重试）")
        if not runner.enqueue(job_id):
            raise HTTPException(409, "任务正在队列或运行中")
        return {"status": "queued", "id": job_id}

    @app.get("/api/jobs/{job_id}/transcript", response_class=PlainTextResponse)
    def transcript(job_id: str) -> str:
        d = job_dir_or_404(job_id)
        f = d / "transcript.txt"
        if not f.is_file():
            raise HTTPException(404, "逐字稿尚未就绪")
        return f.read_text(encoding="utf-8")

    @app.get("/api/jobs/{job_id}/summary", response_class=PlainTextResponse)
    def summary(job_id: str) -> str:
        d = job_dir_or_404(job_id)
        f = d / "summary.md"
        if not f.is_file():
            raise HTTPException(404, "摘要尚未就绪")
        return f.read_text(encoding="utf-8")

    # ---- SSE（§4.6 事件契约）----

    @app.get("/api/jobs/{job_id}/events")
    async def events(job_id: str) -> StreamingResponse:
        d = job_dir_or_404(job_id)
        q, snapshot = runner.subscribe(job_id)

        async def stream():
            try:
                yield format_sse("snapshot", snapshot_payload(snapshot))
                if snapshot.get("stage") in ("done", "failed"):
                    # DR-M4-08：已终态连接在 snapshot 后补发一次终态事件并关闭
                    yield format_sse(snapshot["stage"], snapshot_payload(snapshot))
                    return
                while True:
                    try:
                        item = await asyncio.to_thread(q.get)
                    except queue.Empty:  # pragma: no cover - to_thread 不超时
                        continue
                    if item is None:
                        return
                    event, data = item
                    yield format_sse(event, data)
                    if event in ("done", "failed"):
                        return
            finally:
                runner.unsubscribe(job_id, q)

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app
