"""重叠分块的纯逻辑单测：切分计划 + 信任区合并。不依赖 ffmpeg / 模型。"""

import unittest

from videosummary.models import ChunkResult, Segment
from videosummary.segment.fixed_overlap import FixedOverlapSegmenter


class TestPlan(unittest.TestCase):
    def test_two_chunks_with_overlap(self):
        # 992.5s 视频：600s 块长 + 5s 重叠 → 两块
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(992.5)
        self.assertEqual(len(plans), 2)

        p0, p1 = plans
        # 块 0：首块无头部重叠，尾部扩 5s
        self.assertEqual((p0.window_start, p0.window_end), (0.0, 605.0))
        self.assertEqual((p0.trust_start, p0.trust_end), (0.0, 600.0))
        # 块 1：头部扩 5s，尾块无尾部重叠
        self.assertEqual((p1.window_start, p1.window_end), (595.0, 992.5))
        self.assertEqual((p1.trust_start, p1.trust_end), (600.0, 992.5))

    def test_short_audio_single_chunk(self):
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(100.0)
        self.assertEqual(len(plans), 1)
        self.assertEqual((plans[0].window_start, plans[0].window_end), (0.0, 100.0))

    def test_trust_regions_tile_exactly(self):
        # 信任区必须严丝合缝铺满 [0, duration)，无重叠无缺口
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(1800.0)
        self.assertEqual(len(plans), 3)
        for prev, cur in zip(plans, plans[1:]):
            self.assertAlmostEqual(prev.trust_end, cur.trust_start)
        self.assertEqual(plans[0].trust_start, 0.0)
        self.assertEqual(plans[-1].trust_end, 1800.0)

    def test_invalid_params(self):
        with self.assertRaises(ValueError):
            FixedOverlapSegmenter(chunk_seconds=10)
        with self.assertRaises(ValueError):
            FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=300)
        with self.assertRaises(ValueError):
            FixedOverlapSegmenter().plan(0)


class TestMerge(unittest.TestCase):
    def test_boundary_sentence_kept_from_originating_chunk(self):
        """复现真实案例：597.55s 开始的句子跨界到 605s。

        块 0 窗口含完整音频 → 识别完整（在信任区内，采纳）
        块 1 边缘识别出残缺版 → 起点 597.55 落在信任区 [600,...) 之外，丢弃
        """
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(992.5)

        chunk0 = ChunkResult(text="", segments=[
            Segment(597.55, 605.0, "这次变更的过程也能找到对应的记录。"),  # 完整识别
        ])
        chunk1 = ChunkResult(text="", segments=[
            Segment(2.55, 9.87, "记录再来对照一下……"),  # 窗口相对时间：595+2.55=597.55，跨界残缺版
            Segment(16.07, 17.39, "使用 archive skill"),  # 595+16.07=611.07，信任区内
        ])

        merged = seg.merge(plans, [chunk0, chunk1])
        texts = [s.text for s in merged]
        self.assertIn("这次变更的过程也能找到对应的记录。", texts)
        self.assertNotIn("记录再来对照一下……", texts)  # 残缺版被过滤
        self.assertIn("使用 archive skill", texts)
        # 全局时间正确
        self.assertAlmostEqual(merged[0].start, 597.55, places=2)
        self.assertAlmostEqual(merged[1].start, 611.07, places=2)

    def test_merge_sorted_by_start(self):
        seg = FixedOverlapSegmenter(chunk_seconds=600, overlap_seconds=5)
        plans = seg.plan(1200.0)
        chunk0 = ChunkResult(text="", segments=[Segment(500, 510, "b")])
        chunk1 = ChunkResult(text="", segments=[Segment(5, 10, "a")])  # 全局 605
        merged = seg.merge(plans, [chunk0, chunk1])
        self.assertEqual([s.text for s in merged], ["b", "a"])


if __name__ == "__main__":
    unittest.main()
