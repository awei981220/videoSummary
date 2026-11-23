"""R1/CR-02 复现：job.json 只存 source，不存运行参数；复用输出目录不更新 source。

运行（工作区根目录）：
    $env:PYTHONPATH='src'; python docs/review/records/evidence/cr02_job_params.py

预期：job.json 的键只有 source/stage/progress/error/时间戳；
load_existing 不会把 source 改成新的输入。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "pyproject.toml").is_file() and (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT / "src"))

from videosummary.storage.jobs import Job  # noqa: E402

BASE = Path(__file__).resolve().parent / "work-cr02"
BASE.mkdir(parents=True, exist_ok=True)
root = BASE / "out"

job = Job.create(root, "https://www.bilibili.com/video/BV_original")
print("job.json keys:", sorted(job.read().keys()))
print("job.json:", job.read())

# 模拟第二次 run 用不同 source 复用同一输出目录：
# run_pipeline 只 load_existing，不比较/更新 source。
job2 = Job.load_existing(root)
print("load_existing 后 source:", job2.read()["source"])
print("=> 新输入不会写入 job.json；后续 resume 会使用旧 source")
