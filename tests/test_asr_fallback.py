"""ASR 回退段的信任区夹取（CR-04 回归：无 sentence_info 的非首块不得丢文本）。"""

import unittest

from videosummary.asr.funasr_local import FunAsrLocalBackend
from videosummary.segment.fixed_overlap import FixedOverlapSegmenter


class TestFallbackClamp(unittest.TestCase):
    def test_fallback_segment_of_nonfirst_chunk_survives_merge(self):
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(992.5)

        # 块 1（窗口 595–992.5）无 sentence_info，只有整段文本
        raw = {"text": "第二块的整段转写文本", "sentence_info": []}
        result = FunAsrLocalBackend._normalize(raw, plans[1])

        merged = seg.merge(plans[1:], [result])
        texts = [s.text for s in merged]
        self.assertIn("第二块的整段转写文本", texts)
        # 回退段全局起点 = 信任区起点 600（而非窗口起点 595）
        self.assertAlmostEqual(merged[0].start, 600.0, places=2)

    def test_sentence_info_path_unchanged(self):
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(100.0)
        raw = {
            "text": "你好世界",
            "sentence_info": [{"start": 1000, "end": 2500, "sentence": "你好世界"}],
        }
        result = FunAsrLocalBackend._normalize(raw, plans[0])
        self.assertEqual(len(result.segments), 1)
        self.assertAlmostEqual(result.segments[0].start, 1.0)
        self.assertAlmostEqual(result.segments[0].end, 2.5)


if __name__ == "__main__":
    unittest.main()
