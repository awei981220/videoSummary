"""事件日志（M5，docs/DESIGN.md v1.15 §4.1）：events.log JSONL 版本化 schema。

- schema v1：必填 `{v, ts, run_id, seq, event_type, stage}`；可选 `detail` /
  `kind` / `slice_index` / `slice_count` / `attempt` / `result` / `elapsed_s` /
  `wait_s` / `error_kind`；`detail` 仅为人类可读文本，解析方不得依赖其文案；
- `run_id`：每次 run/resume 执行生成一个（与 job_id 同式），区分跨执行累积的事件；
- `seq`：同一 run_id 内单调递增（并发事件排序依据，DR-M5-09）；
- EventSink 是 pipeline 内唯一出口（DR-M5-08）：补 v/ts/run_id/seq →
  `event_writer(event)` 落盘 → `detail` 转发 `on_event`（CLI/SSE 透出，签名不变）；
- 旁路纪律（DR-M5-09）：writer 的一切异常吞掉，绝不影响主流程；
  map 并发下 EventSink 内部加锁，每行一次追加写；
- 崩溃容错（DR-M5-07）：read_events 跳过任何不可解析行（含末尾半行）。
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .models import JobStage

#: events.log 的 schema 版本（§4.1）
SCHEMA_VERSION = 1

EventWriter = Callable[[dict], None]
StageHook = Callable[[JobStage, str], None]


def new_run_id() -> str:
    """每次 run/resume 执行一个 run_id（与 job_id 同式：时间戳 + 随机 4 位）。"""
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventSink:
    """pipeline 事件唯一出口：落盘 + 转发。

    - `emit(event, forward=...)`：补 v/ts/run_id/seq 后写 event_writer，
      再按 forward 透传给原 on_event 钩子；
    - `stage_event(stage, detail)`：阶段/进度/终态事件（event_type="stage"）；
    - `llm_event(event)`：LLM 调用级事件——固定补 `event_type="llm"`、
      `stage="summarizing"`（DR-M5-11），detail 存在时透出到 summarizing 阶段。
    """

    def __init__(
        self,
        output: Path,
        on_event: StageHook,
        event_writer: EventWriter | None = None,
    ):
        self._on_event = on_event
        self._writer = event_writer or self._make_file_writer(Path(output) / "events.log")
        self.run_id = new_run_id()
        self._seq = 0
        self._lock = threading.Lock()

    @staticmethod
    def _make_file_writer(path: Path) -> EventWriter:
        def write(event: dict) -> None:
            line = json.dumps(event, ensure_ascii=False)
            with path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")  # 每行一次追加写（尽力单行原子性）

        return write

    def emit(self, event: dict, *, forward: tuple[JobStage, str] | None = None) -> None:
        with self._lock:
            # 锁覆盖 writer（CR-M5-01）：map 并发下串行化写，保证行序与 seq 一致
            self._seq += 1
            full: dict[str, Any] = {
                "v": SCHEMA_VERSION,
                "ts": _utc_now(),
                "run_id": self.run_id,
                "seq": self._seq,
                **event,
            }
            try:
                self._writer(full)
            except Exception:
                pass  # 旁路（DR-M5-09）：日志失败绝不影响主流程
        if forward is not None:
            self._on_event(*forward)  # 原钩子（CLI 打印 / SSE 桥接），语义不变

    def stage_event(self, stage: JobStage, detail: Any) -> None:
        text = str(detail)
        self.emit(
            {"event_type": "stage", "stage": stage.value, "detail": text},
            forward=(stage, text),
        )

    def llm_event(self, event: dict) -> None:
        # DR-M5-11：LLM 行的 event_type/stage 由 Sink 写死，不依赖调用方
        detail = event.get("detail")
        forward = (JobStage.SUMMARIZING, str(detail)) if detail is not None else None
        self.emit({"event_type": "llm", "stage": JobStage.SUMMARIZING.value, **event}, forward=forward)


def read_events(path: Path) -> list[dict]:
    """读取 events.log；跳过任何不可解析行（含崩溃留下的末尾半行，DR-M5-07）。"""
    events: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events
