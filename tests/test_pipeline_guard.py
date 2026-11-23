"""run_pipeline 的 source 冲突护栏（CR-02 回归：目录复用不得静默混用来源）。

source 冲突必须在任何外部工具（ffmpeg/yt-dlp/FunASR）介入之前 fail fast，
因此本测试是纯逻辑单测，不需要 ffmpeg/模型。
"""

import tempfile
import unittest
from pathlib import Path

from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job


class TestSourceGuard(unittest.TestCase):
    def test_source_mismatch_fails_fast(self):
        with tempfile.TemporaryDirectory() as tmp:
            Job.create(Path(tmp), "https://example.com/video-a", {"chunk_seconds": 600})
            with self.assertRaises(RuntimeError) as ctx:
                run_pipeline("https://example.com/video-b", Path(tmp))
            self.assertIn("来源不同", str(ctx.exception))

    def test_same_source_accepted_and_params_updated(self):
        with tempfile.TemporaryDirectory() as tmp:
            Job.create(Path(tmp), "https://example.com/video-a", {"chunk_seconds": 600})
            # 相同 source 会通过护栏；随后因本地无 ffmpeg/网络而失败属预期，
            # 这里只验证护栏放行且 params 已更新为本次值
            try:
                run_pipeline("https://example.com/video-a", Path(tmp), chunk_seconds=300)
            except Exception:
                pass
            self.assertEqual(Job.load_existing(Path(tmp)).read_params()["chunk_seconds"], 300)


if __name__ == "__main__":
    unittest.main()
