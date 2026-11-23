"""OpenAI 兼容摘要器（M2 实现调用逻辑，M1 仅搭好骨架与配置检查）。

配置来源：~/.videosummary/config.toml 的 [llm] 段，或环境变量
VIDEOSUMMARY_LLM_BASE_URL / VIDEOSUMMARY_LLM_API_KEY / VIDEOSUMMARY_LLM_MODEL。
未配置时 is_configured=False，pipeline 会跳过摘要阶段并给出提示。
"""

from __future__ import annotations

from ..config import LLMConfig
from ..models import Segment


class OpenAICompatSummarizer:
    def __init__(self, config: LLMConfig):
        self.config = config

    @property
    def is_configured(self) -> bool:
        return self.config.configured

    def summarize(self, segments: list[Segment], *, title: str = "") -> str:
        if not self.is_configured:
            raise RuntimeError(
                "LLM 未配置：请在 ~/.videosummary/config.toml 填写 [llm] "
                "base_url / api_key / model，或用 VIDEOSUMMARY_LLM_* 环境变量"
            )
        # TODO(M2): map-reduce —— 按时间窗切片 → 各片并行摘要 → 六段式合并
        raise NotImplementedError("M2 实现：map-reduce 摘要")
