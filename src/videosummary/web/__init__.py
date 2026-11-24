"""videoSummary Web 服务（M4）：FastAPI 应用 + JobRunner 单 Worker。"""

from .app import create_app, default_jobs_root, validate_loopback_host
from .runner import JobRunner

__all__ = ["create_app", "default_jobs_root", "validate_loopback_host", "JobRunner"]
