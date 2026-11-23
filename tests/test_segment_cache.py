"""分块 sidecar 缓存校验的纯逻辑单测。

CR-01 回归：参数/窗口/源音频变化 → 旧块必须重切。
CR-12 回归：sidecar 元数据匹配但块自身损坏/截断 → 必须判失效（现场 probe）。
"""

import json
import tempfile
import unittest
from pathlib import Path

from videosummary.segment.fixed_overlap import FixedOverlapSegmenter, _sidecar_valid

HASH_A = "a" * 64
HASH_B = "b" * 64


def _sidecar(seg: FixedOverlapSegmenter, plan, duration: float = 992.5, audio_hash: str = HASH_A) -> dict:
    return {
        "segmenter": seg.signature(),
        "window_start": plan.window_start,
        "window_end": plan.window_end,
        "audio_duration": duration,
        "audio_hash": audio_hash,
        "chunk_duration": plan.window_end - plan.window_start,
    }


class TestSidecarValid(unittest.TestCase):
    def setUp(self):
        self.seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        self.plans = self.seg.plan(992.5)

    def test_matching_sidecar_accepted(self):
        data = _sidecar(self.seg, self.plans[0])
        self.assertTrue(_sidecar_valid(data, self.plans[0], self.seg.signature(), 992.5, HASH_A))

    def test_param_change_invalidates(self):
        # 300s 首跑 → 600s 续跑：旧块必须失效（CR-01 复现场景）
        old = FixedOverlapSegmenter(chunk_seconds=300, overlap_seconds=5)
        stale = _sidecar(old, old.plan(992.5)[0])
        self.assertFalse(_sidecar_valid(stale, self.plans[0], self.seg.signature(), 992.5, HASH_A))

    def test_window_mismatch_invalidates(self):
        bad = _sidecar(self.seg, self.plans[0])
        bad["window_start"] += 1.0
        self.assertFalse(_sidecar_valid(bad, self.plans[0], self.seg.signature(), 992.5, HASH_A))

    def test_source_duration_change_invalidates(self):
        data = _sidecar(self.seg, self.plans[0])
        self.assertFalse(_sidecar_valid(data, self.plans[0], self.seg.signature(), 800.0, HASH_A))

    def test_source_content_change_invalidates(self):
        # 时长相同但内容不同的源音频：audio_hash 不一致 → 失效（CR-11 联动）
        data = _sidecar(self.seg, self.plans[0])
        self.assertFalse(_sidecar_valid(data, self.plans[0], self.seg.signature(), 992.5, HASH_B))

    def test_missing_chunk_duration_invalidates(self):
        data = _sidecar(self.seg, self.plans[0])
        del data["chunk_duration"]
        self.assertFalse(_sidecar_valid(data, self.plans[0], self.seg.signature(), 992.5, HASH_A))

    def test_missing_keys_invalidate(self):
        self.assertFalse(_sidecar_valid({}, self.plans[0], self.seg.signature(), 992.5, HASH_A))


class TestSidecarOnDisk(unittest.TestCase):
    def setUp(self):
        self.seg = FixedOverlapSegmenter()
        self.plan = self.seg.plan(100.0)[0]

    def _write_chunk(self, out: Path, sidecar: dict | None = None, size: int = 100):
        (out / self.plan.name).write_bytes(b"\x00" * size)
        if sidecar is not None:
            (out / f"{Path(self.plan.name).stem}.json").write_text(
                json.dumps(sidecar), encoding="utf-8"
            )

    def test_missing_files_or_sidecar_do_not_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertFalse(self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A))  # 无块文件
            self._write_chunk(out)
            self.assertFalse(self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A))  # 无 sidecar
            (out / f"{Path(self.plan.name).stem}.json").write_text("not json", encoding="utf-8")
            self.assertFalse(self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A))  # sidecar 损坏

    def test_valid_metadata_and_probe_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self._write_chunk(out, _sidecar(self.seg, self.plan, 100.0))
            probe = lambda p: 100.0  # 模拟 ffprobe：块自身可解码且时长吻合
            self.assertTrue(
                self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A, probe=probe)
            )

    def test_truncated_chunk_rejected(self):
        """CR-12 回归：元数据匹配的截断块（probe 时长远小于窗口）必须判失效。"""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self._write_chunk(out, _sidecar(self.seg, self.plan, 100.0), size=100)
            probe = lambda p: 3.2  # 截断：只剩 3.2s
            self.assertFalse(
                self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A, probe=probe)
            )

    def test_undecodable_chunk_rejected(self):
        """CR-12 回归：块自身不可解码（probe 抛异常）必须判失效。"""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self._write_chunk(out, _sidecar(self.seg, self.plan, 100.0), size=100)

            def probe(p):
                raise RuntimeError("invalid data found when processing input")

            self.assertFalse(
                self.seg.sidecar_matches(out, self.plan, 100.0, HASH_A, probe=probe)
            )


if __name__ == "__main__":
    unittest.main()
