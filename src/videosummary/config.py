"""配置加载：~/.videosummary/config.toml + 环境变量覆盖。

LLM 默认留空：未配置时摘要阶段明确跳过，不报错。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # Python 3.10 回退（pyproject 声明 tomli 条件依赖）
    import tomli as tomllib

CONFIG_DIR = Path.home() / ".videosummary"
CONFIG_PATH = CONFIG_DIR / "config.toml"
DEFAULT_CACHE = Path.home() / ".cache" / "videosummary"


@dataclass
class LLMConfig:
    """OpenAI 兼容接口配置。base_url/api_key/model 缺一即视为未配置。

    数值项（timeout_seconds / max_retries / max_tokens / map_workers）
    仅来自 config.toml 的 [llm] 表；环境变量只覆盖三要素（docs/DESIGN.md §4.3）。
    """

    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout_seconds: int = 120  # v1.13：默认 60 → 120（长视频摘要片生成可超过 60s）
    max_retries: int = 3
    max_tokens: int = 4096
    map_workers: int = 4

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)


@dataclass
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    cache_dir: Path = DEFAULT_CACHE  # 模型与便携工具的持久缓存


def load_config(path: Path | None = None) -> Config:
    if path is None:
        # VIDEOSUMMARY_CONFIG 可整体改道配置文件（测试隔离/多配置切换）
        env_path = os.environ.get("VIDEOSUMMARY_CONFIG")
        path = Path(env_path).expanduser() if env_path else CONFIG_PATH
    data: dict = {}
    if path.is_file():
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    llm_data = data.get("llm", {})
    cfg = Config(
        llm=LLMConfig(
            base_url=llm_data.get("base_url", ""),
            api_key=llm_data.get("api_key", ""),
            model=llm_data.get("model", ""),
            timeout_seconds=int(llm_data.get("timeout_seconds", 120)),
            max_retries=int(llm_data.get("max_retries", 3)),
            max_tokens=int(llm_data.get("max_tokens", 4096)),
            map_workers=int(llm_data.get("map_workers", 4)),
        ),
        cache_dir=Path(data.get("cache_dir", str(DEFAULT_CACHE))).expanduser(),
    )
    # 环境变量优先于配置文件
    cfg.llm.base_url = os.environ.get("VIDEOSUMMARY_LLM_BASE_URL", cfg.llm.base_url)
    cfg.llm.api_key = os.environ.get("VIDEOSUMMARY_LLM_API_KEY", cfg.llm.api_key)
    cfg.llm.model = os.environ.get("VIDEOSUMMARY_LLM_MODEL", cfg.llm.model)
    if cache := os.environ.get("VIDEOSUMMARY_CACHE"):
        cfg.cache_dir = Path(cache).expanduser()
    return cfg
