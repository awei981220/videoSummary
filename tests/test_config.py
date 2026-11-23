"""配置加载的纯逻辑单测（toml 解析、环境变量覆盖、默认值）。"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from videosummary.config import load_config


class TestConfig(unittest.TestCase):
    def test_defaults_llm_unconfigured(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(Path(tmp) / "missing.toml")
            self.assertFalse(cfg.llm.configured)
            self.assertEqual(cfg.llm.base_url, "")

    def test_toml_file_parsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.toml"
            path.write_text(
                '[llm]\nbase_url = "https://api.example.com/v1"\napi_key = "k"\nmodel = "m"\n',
                encoding="utf-8",
            )
            cfg = load_config(path)
            self.assertTrue(cfg.llm.configured)
            self.assertEqual(cfg.llm.model, "m")

    def test_env_overrides_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.toml"
            path.write_text('[llm]\nmodel = "file-model"\n', encoding="utf-8")
            with mock.patch.dict(os.environ, {"VIDEOSUMMARY_LLM_MODEL": "env-model"}):
                cfg = load_config(path)
            self.assertEqual(cfg.llm.model, "env-model")


if __name__ == "__main__":
    unittest.main()
