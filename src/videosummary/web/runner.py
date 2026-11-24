"""JobRunner：进程内 FIFO 队列 + 单工作线程串行执行 run_pipeline（§4.6）。

- 单 Worker：ASR 吃满 CPU，排队即可（§4.1）；enqueue 幂等防重（在队/运行中 → False）。
- SSE 桥接：pipeline 的 on_event → 按 job_id 分发给订阅者；终态推送 done/failed 后
  向各订阅队列写入关闭信号 None。
- 快照/订阅竞态闭合（DR-M4-04）：subscribe() 在同一把 per-job 锁内
  「先注册订阅、再读 job.json 生成快照」——订阅后发生的事件必达；
  允许快照与紧随其后的同阶段事件重复（客户端幂等渲染），不允许丢失。

注入缝：JobRunner(pipeline_fn=...) 可注入 fake（默认 run_pipeline），测试纪律同 M1–M3。
"""

from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
from typing import Any, Callable

from ..models import JobStage
from ..pipeline import run_pipeline
from ..storage.jobs import PARAM_KEYS, Job

#: 终态事件名（推送后向订阅队列写关闭信号）
TERMINAL_EVENTS = frozenset({"done", "failed"})


class JobRunner:
    def __init__(self, jobs_root: Path, pipeline_fn: Callable[..., Any] | None = None):
        self.jobs_root = Path(jobs_root)
        self.pipeline_fn = pipeline_fn or run_pipeline
        self._queue: queue.Queue[str] = queue.Queue()
        self._active: set[str] = set()  # 在队或运行中的 job_id
        self._subscribers: dict[str, list[queue.Queue]] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._worker: threading.Thread | None = None

    # ---- 订阅（SSE 桥接，DR-M4-04）----

    def _job_lock(self, job_id: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(job_id, threading.Lock())

    def subscribe(self, job_id: str) -> tuple["queue.Queue", dict[str, Any]]:
        """注册订阅并生成快照（原子）：返回 (事件队列, 快照)。

        队列元素：(event, data) 元组；None 为关闭信号（终态推送后写入）。
        """
        q: queue.Queue = queue.Queue()
        with self._job_lock(job_id):
            self._subscribers.setdefault(job_id, []).append(q)
            snapshot = Job.load_existing(self.jobs_root / job_id).read()
        return q, snapshot

    def unsubscribe(self, job_id: str, q: "queue.Queue") -> None:
        with self._job_lock(job_id):
            subs = self._subscribers.get(job_id, [])
            if q in subs:
                subs.remove(q)

    def publish(self, job_id: str, event: str, data: dict[str, Any]) -> None:
        with self._job_lock(job_id):
            subs = list(self._subscribers.get(job_id, []))
        for q in subs:
            q.put((event, data))
        if event in TERMINAL_EVENTS:
            for q in subs:
                q.put(None)  # 终态后关闭流（§4.6）

    # ---- 队列与单 Worker ----

    def is_active(self, job_id: str) -> bool:
        """job_id 在队或运行中（路由据此返回 409）。"""
        with self._guard:
            return job_id in self._active

    def wait_idle(self, timeout: float = 10.0) -> bool:
        """等待队列清空且 Worker 空闲（测试拆除前调用，避免句柄占用）。"""
        import time

        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._guard:
                if not self._active and self._queue.empty():
                    return True
            time.sleep(0.02)
        return False

    def enqueue(self, job_id: str) -> bool:
        """入队；已在队/运行中 → False（不重复入队）。"""
        with self._guard:
            if job_id in self._active:
                return False
            self._active.add(job_id)
        self._queue.put(job_id)
        self._ensure_worker()
        return True

    def _ensure_worker(self) -> None:
        with self._guard:
            if self._worker is not None and self._worker.is_alive():
                return
            self._worker = threading.Thread(
                target=self._loop, name="videosummary-worker", daemon=True
            )
            self._worker.start()

    def _loop(self) -> None:
        while True:
            try:
                job_id = self._queue.get(timeout=0.2)
            except queue.Empty:
                with self._guard:
                    if self._queue.empty():
                        self._worker = None  # 空闲退出；submit 侧会重建
                        return
                continue
            try:
                self._run_one(job_id)
            finally:
                with self._guard:
                    self._active.discard(job_id)

    # ---- 执行 ----

    def _run_one(self, job_id: str) -> None:
        job_dir = self.jobs_root / job_id
        job = Job.load_existing(job_dir)
        data = job.read()
        # 参数一律以 job.json 持久化的为准（§4.1.1 规则 2，run/resume 同一口径）
        params = {
            k: v for k, v in (data.get("params") or {}).items()
            if k in PARAM_KEYS and v is not None
        }

        def on_event(stage: JobStage, detail: Any) -> None:
            state = job.read()
            payload = {
                "job_id": job_id,
                "stage": state.get("stage"),
                "progress": state.get("progress"),
                "detail": str(detail),
                "error": state.get("error"),
            }
            if stage.is_terminal:
                return  # 终态由下方统一推送（含 error 收集）
            event = "progress" if state.get("progress") is not None else "stage"
            self.publish(job_id, event, payload)

        try:
            self.pipeline_fn(data["source"], job_dir, on_event=on_event, **params)
            state = job.read()
            self.publish(job_id, "done", {
                "job_id": job_id, "stage": "done",
                "progress": state.get("progress"), "detail": "完成", "error": None,
            })
        except Exception as exc:
            state = job.read()
            if state.get("stage") != JobStage.FAILED.value:
                job.set_stage(JobStage.FAILED, error=str(exc))
                state = job.read()
            self.publish(job_id, "failed", {
                "job_id": job_id, "stage": "failed",
                "progress": state.get("progress"), "detail": "失败",
                "error": state.get("error") or str(exc),
            })


def format_sse(event: str, data: dict[str, Any]) -> str:
    """SSE 帧：`event: <type>` + `data: <json>`。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
