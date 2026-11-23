"""pipeline 续跑与恢复的行为测试（注入假后端，纯逻辑，不依赖 ffmpeg/模型）。

CR-13 回归：损坏的 audio.wav 必须触发重归一化而不是 FAILED。
"""

import tempfile
import unittest
from pathlib import Path

from fake_backends import FakeASRBackend, FakeAudioBackend, FakeSegmenter
import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job


def _run(media: Path, out: Path):
    return run_pipeline(
        str(media), out,
        audio_backend=FakeAudioBackend(),
        segmenter=FakeSegmenter(),
        asr_backend=FakeASRBackend(),
    )


class TestPipelineResume(unittest.TestCase):
    def test_happy_path_reaches_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            txt = _run(media, out)
            self.assertTrue(txt.exists())
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")
            self.assertIn("你好世界", txt.read_text(encoding="utf-8"))

    def test_corrupt_audio_triggers_renormalize_not_failure(self):
        """CR-13：第一次跑完后破坏 audio.wav，续跑必须恢复并 done。"""
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            _run(media, out)

            (out / "audio.wav").write_bytes(b"not a wav fi")  # 模拟半写/损坏产物

            txt = _run(media, out)  # 不应抛异常
            job = Job.load_existing(out).read()
            self.assertEqual(job["stage"], "done")
            self.assertIsNone(job["error"])
            self.assertTrue(txt.exists())
            # audio.wav 已被重建为有效内容
            self.assertTrue((out / "audio.wav").read_bytes().startswith(b"WAV"))

    def test_resume_rerun_stays_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "v.mp4"
            media.write_bytes(b"fake media")
            out = Path(tmp) / "out"
            _run(media, out)
            _run(media, out)  # 幂等重跑
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")


if __name__ == "__main__":
    unittest.main()
