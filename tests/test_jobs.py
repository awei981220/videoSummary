"""job.json 参数持久化与状态存储的纯逻辑单测（CR-01/CR-02 回归）。"""

import json
import tempfile
import unittest
from pathlib import Path

from videosummary.models import JobStage
from videosummary.storage.jobs import Job


class TestJobParams(unittest.TestCase):
    def test_create_persists_params(self):
        with tempfile.TemporaryDirectory() as tmp:
            params = {
                "chunk_seconds": 300, "overlap_seconds": 10,
                "language": "zh", "hotwords": ["记录"], "summarize": False,
            }
            Job.create(Path(tmp), "https://example.com/v", params)
            data = Job.load_existing(Path(tmp)).read()
            self.assertEqual(data["source"], "https://example.com/v")
            self.assertEqual(data["params"]["chunk_seconds"], 300)
            self.assertEqual(data["params"]["summarize"], False)
            self.assertEqual(data["params"]["hotwords"], ["记录"])

    def test_read_params_missing_on_legacy_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.json"
            path.write_text(json.dumps({"id": "x", "source": "s", "stage": "queued"}), encoding="utf-8")
            self.assertEqual(Job.load_existing(Path(tmp)).read_params(), {})

    def test_update_params_filters_unknown_keys_and_keeps_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Job.create(Path(tmp), "s", {"chunk_seconds": 600})
            job.set_stage(JobStage.TRANSCRIBING, progress=0.5)
            job.update_params({"chunk_seconds": 300, "summarize": False, "evil_key": 1})
            data = job.read()
            self.assertEqual(data["stage"], "transcribing")  # 状态不被参数更新覆盖
            self.assertEqual(data["params"], {"chunk_seconds": 300, "summarize": False})

    def test_load_existing_missing_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                Job.load_existing(Path(tmp))

    def test_set_stage_keeps_params(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Job.create(Path(tmp), "s", {"chunk_seconds": 300})
            job.set_stage(JobStage.SEGMENTING)
            self.assertEqual(job.read()["params"]["chunk_seconds"], 300)


if __name__ == "__main__":
    unittest.main()
