"""测试环境隔离：把配置文件指向不存在的路径。

任何调用 run_pipeline / load_config 的测试模块都应在顶部 `import testenv`，
避免读到真实 `~/.videosummary/config.toml`（M2 起配置了真实 LLM，不隔离
会导致测试发起真实 LLM 调用）。
"""

import os
import tempfile
from pathlib import Path

os.environ.setdefault(
    "VIDEOSUMMARY_CONFIG",
    str(Path(tempfile.gettempdir()) / "videosummary-tests-nonexistent-config.toml"),
)
