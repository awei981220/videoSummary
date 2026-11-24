"""任务状态存储：job.json 即状态机，文件系统即数据库。

原子更新：先写临时文件再 os.replace，防止进程中断留下半写状态
（类比双缓冲）。服务重启后扫描 jobs 目录即可恢复未完成任务。

续跑契约（docs/DESIGN.md §4.1.1）：运行参数随任务持久化在 params 字段，
resume 一律读取 params 而不是用默认值。
"""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..models import JobStage


def _read_text_retry(path: Path, attempts: int = 50) -> str:
    """Windows 下 os.replace 瞬间目标文件短暂不可读，做有限重试（M4 并发读写）。"""
    for i in range(attempts):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.01)
    raise AssertionError("unreachable")

#: 随任务持久化的运行参数键（docs/DESIGN.md §4.1）
PARAM_KEYS = ("chunk_seconds", "overlap_seconds", "language", "hotwords", "summarize")


class Job:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "job.json"

    @classmethod
    def create(cls, root: Path, source: str, params: dict[str, Any] | None = None) -> "Job":
        root.mkdir(parents=True, exist_ok=True)
        job = cls(root)
        job._write(
            {
                "id": root.name or uuid.uuid4().hex[:8],
                "source": source,
                "stage": JobStage.QUEUED.value,
                "progress": None,
                "error": None,
                "params": dict(params or {}),
                "created_at": _now(),
                "updated_at": _now(),
            }
        )
        return job

    @classmethod
    def load_existing(cls, root: Path) -> "Job":
        """加载已有任务（断点续跑入口）。job.json 不存在则报错。"""
        job = cls(root)
        if not job.path.is_file():
            raise FileNotFoundError(f"任务记录不存在: {job.path}")
        job.read()  # 校验 JSON 可解析
        return job

    def read(self) -> dict[str, Any]:
        return json.loads(_read_text_retry(self.path))

    def read_params(self) -> dict[str, Any]:
        """读取持久化的运行参数；旧版 job.json 无 params 时返回 {}。"""
        params = self.read().get("params")
        return dict(params) if isinstance(params, dict) else {}

    def update_params(self, params: dict[str, Any]) -> None:
        """以本次运行参数为准更新 params（下游产物按签名机制自动失效）。"""
        data = self.read()
        data["params"] = {k: params.get(k) for k in PARAM_KEYS if k in params}
        data["updated_at"] = _now()
        self._write(data)

    def set_stage(self, stage: JobStage, *, progress: float | None = None, error: str | None = None) -> None:
        data = self.read() if self.path.exists() else {}
        data.update(
            stage=stage.value,
            progress=progress,
            error=error,
            updated_at=_now(),
        )
        self._write(data)

    def _write(self, data: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        # Windows：读方句柄未带 FILE_SHARE_DELETE 时 replace 瞬时失败，有限重试（M4）
        for i in range(50):
            try:
                os.replace(tmp, self.path)  # 同卷内原子替换
                return
            except PermissionError:
                if i == 49:
                    raise
                time.sleep(0.01)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
