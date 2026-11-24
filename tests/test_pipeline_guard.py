"""run_pipeline 的 source 护栏（CR-02/CR-14 回归）。

CR-02：source 冲突必须在任何外部工具介入之前 fail fast。
CR-14：同一本地文件的相对/绝对路径写法不得误判为来源不同。
"""

import os
import tempfile
import unittest
from pathlib import Path

from fake_backends import FakeASRBackend, FakeAudioBackend, FakeSegmenter
import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job


class FakeIngester:
    """假接入器：不触网，返回固定媒体文件并记录调用参数。"""

    def __init__(self, media: Path):
        self.media = media
        self.calls: list[tuple[str, str]] = []

    def fetch(self, source: str, source_dir: Path):
        self.calls.append((source, str(source_dir)))
        return self.media, {"title": "fake"}


class TestSourceGuard(unittest.TestCase):
    def test_source_mismatch_fails_fast(self):
        with tempfile.TemporaryDirectory() as tmp:
            Job.create(Path(tmp), "https://example.com/video-a", {"chunk_seconds": 600})
            with self.assertRaises(RuntimeError) as ctx:
                run_pipeline("https://example.com/video-b", Path(tmp))
            self.assertIn("来源不同", str(ctx.exception))

    def test_same_source_accepted_and_params_updated(self):
        """CR-M3-03：相同 source 放行后走完整流水线成功，params 以本次值为准。"""
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            Job.create(out, "https://example.com/video-a", {"chunk_seconds": 600})
            txt = run_pipeline(
                "https://example.com/video-a",
                out,
                chunk_seconds=300,
                ingester=FakeIngester(media),
                audio_backend=FakeAudioBackend(),
                segmenter=FakeSegmenter(),
                asr_backend=FakeASRBackend(),
                tool_locator=lambda name: f"/fake/{name}",
            )
            self.assertTrue(txt.exists())
            self.assertEqual(Job.load_existing(out).read_params()["chunk_seconds"], 300)

    def test_fresh_url_run_downloads_into_source_dir(self):
        """CR-M3-01 回归：全新 URL 任务经 DOWNLOADING → done，媒体落盘 source/ 子目录。"""
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            ingester = FakeIngester(media)
            txt = run_pipeline(
                "https://example.com/video-new",
                out,
                ingester=ingester,
                audio_backend=FakeAudioBackend(),
                segmenter=FakeSegmenter(),
                asr_backend=FakeASRBackend(),
                tool_locator=lambda name: f"/fake/{name}",
            )
            self.assertTrue(txt.exists())
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")
            self.assertEqual(
                ingester.calls,
                [("https://example.com/video-new", str(out / "source"))],
            )

    def test_relative_and_absolute_path_treated_as_same_source(self):
        """CR-14：同一文件的相对路径与绝对路径是同一来源，不得 fail fast。"""
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            Job.create(out, str(media), {"chunk_seconds": 600})  # 绝对路径建档
            cwd = os.getcwd()
            os.chdir(tmp)  # 相对路径重跑（跨盘 relpath 不可用，用 chdir 模拟）
            try:
                run_pipeline(
                    "./v.mp4", out,
                    audio_backend=FakeAudioBackend(),
                    segmenter=FakeSegmenter(),
                    asr_backend=FakeASRBackend(),
                )
            finally:
                os.chdir(cwd)
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")


if __name__ == "__main__":
    unittest.main()
