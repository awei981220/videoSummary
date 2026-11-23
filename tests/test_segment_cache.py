"""分块 sidecar 缓存校验的纯逻辑单测（CR-01 回归：旧块错配必须重切）。"""

import json
import tempfile
import unittest
from pathlib import Path

from videosummary.segment.fixed_overlap import FixedOverlapSegmenter, _sidecar_valid


def _sidecar(seg: FixedOverlapSegmenter, plan, duration: float) -> dict:
    return {
        "segmenter": seg.signature(),
        "window_start": plan.window_start,
        "window_end": plan.window_end,
        "audio_duration": 992.5,
    }


class TestSidecarValid(unittest.TestCase):
    def setUp(self):
        self.seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        self.plans = self.seg.plan(992.5)

    def test_matching_sidecar_accepted(self):
        self.assertTrue(_sidecar_valid(_sidecar(self.seg, self.plans[0], 992.5), self.plans[0], self.seg.signature(), 992.5))

    def test_param_change_invalidates(self):
        # 300s 首跑 → 600s 续跑：旧块必须失效（CR-01 复现场景）
        old = FixedOverlapSegmenter(chunk_seconds=300, overlap_seconds=5)
        old_plans = old.plan(992.5)
        stale = _sidecar(old, old_plans[0], 992.5)
        self.assertFalse(_sidecar_valid(stale, self.plans[0], self.seg.signature(), 992.5))

    def test_window_mismatch_invalidates(self):
        bad = _sidecar(self.seg, self.plans[0], 992.5)
        bad["window_start"] += 1.0
        self.assertFalse(_sidecar_valid(bad, self.plans[0], self.seg.signature(), 992.5))

    def test_duration_change_invalidates(self):
        self.assertFalse(
            _sidecar_valid(_sidecar(self.seg, self.plans[0], 992.5), self.plans[0], self.seg.signature(), 800.0)
        )

    def test_missing_keys_invalidate(self):
        self.assertFalse(_sidecar_valid({}, self.plans[0], self.seg.signature(), 992.5))


class TestSidecarOnDisk(unittest.TestCase):
    def test_missing_files_or_sidecar_do_not_match(self):
        seg = FixedOverlapSegmenter()
        plan = seg.plan(100.0)[0]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertFalse(seg.sidecar_matches(out, plan, 100.0))  # 无块文件
            (out / plan.name).write_bytes(b"\x00" * 100)
            self.assertFalse(seg.sidecar_matches(out, plan, 100.0))  # 无 sidecar
            (out / f"{Path(plan.name).stem}.json").write_text("not json", encoding="utf-8")
            self.assertFalse(seg.sidecar_matches(out, plan, 100.0))  # sidecar 损坏


if __name__ == "__main__":
    unittest.main()
