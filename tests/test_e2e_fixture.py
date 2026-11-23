"""M1 自动化验收（docs/DESIGN.md v1.2 §6.1A）：合成 fixture + mock ASR 端到端。

fixture：ffmpeg 合成 1205s 16kHz 单声道 WAV（440Hz 背景音，595–607s 叠加
880Hz 标记音）。归一化与切片走真实 ffmpeg；ASR 为可控 mock——块 0 返回
597.5s 起的跨界句（完整版），块 1 返回其重叠带残缺版（应被信任区丢弃）。

验收点（§6.1A 期望）：
1. 合并结果在 600s 边界无缺口、无重复（跨界句完整保留、残缺版丢弃）；
2. 续跑不重切有效块（chunk mtime 不变）；
3. chunk_seconds 变化触发全部重切（sidecar 签名失效）；
无 sentence_info 的回退块由 tests/test_asr_fallback.py 覆盖（CR-04）。

无 ffmpeg/ffprobe 时跳过（Fixture 属 Gate A 证据，评测环境需完全权限，
见 R2/R3-baseline §2 的临时目录说明）。
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from videosummary.deps import locate_tool
from videosummary.models import ChunkResult, Segment
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job

FFMPEG = locate_tool("ffmpeg")
FFPROBE = locate_tool("ffprobe")

DURATION = 1205.0  # 3 块：[0,600) [600,1200) [1200,1205]


class MockASR:
    """可控 mock：按块返回固定句段（窗口相对时间）。"""

    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        results = []
        for plan, _path in chunks:
            if plan.index == 0:
                segs = [
                    Segment(100.0, 102.0, "第一块正常句"),
                    Segment(597.5, 605.0, "记录边界句完整版"),  # 起点在信任区 [0,600)
                ]
            elif plan.index == 1:
                segs = [
                    Segment(2.5, 10.0, "记录边界句残缺版"),  # 全局 597.5 → 应丢弃
                    Segment(16.0, 18.0, "第二块正常句"),  # 全局 611.0 → 保留
                ]
            else:
                segs = [Segment(3.0, 5.0, "末尾句")]
            results.append(ChunkResult(text="".join(s.text for s in segs), segments=segs))
        return results

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return False  # mock 无缓存：每次都"重转"（成本为零）


def _make_fixture(path: Path) -> None:
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={DURATION}",
            "-f", "lavfi", "-i", "sine=frequency=880:duration=12",
            "-filter_complex", "[1]adelay=595000|595000[d];[0][d]amix=inputs=2:normalize=0",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(path),
        ],
        check=True,
    )


def _chunk_mtimes(out: Path) -> dict[str, float]:
    return {p.name: p.stat().st_mtime for p in sorted((out / "chunks").glob("chunk_*.wav"))}


@unittest.skipUnless(FFMPEG and FFPROBE, "需要 ffmpeg/ffprobe 可用")
class TestM1FixtureE2E(unittest.TestCase):
    def test_boundary_resume_and_reparam(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "fixture.wav"
            _make_fixture(media)
            out = Path(tmp) / "out"

            # ---- 首跑：600s 边界合并 ----
            txt = run_pipeline(str(media), out, asr_backend=MockASR())
            job = Job.load_existing(out).read()
            self.assertEqual(job["stage"], "done")
            self.assertTrue(txt.exists())

            payload = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
            texts = [s["text"] for s in payload["segments"]]
            self.assertIn("记录边界句完整版", texts)      # 跨界句完整保留
            self.assertNotIn("记录边界句残缺版", texts)   # 重叠带残缺版被丢弃
            self.assertIn("第二块正常句", texts)
            boundary = next(s for s in payload["segments"] if s["text"] == "记录边界句完整版")
            self.assertAlmostEqual(boundary["start"], 597.5, places=2)
            self.assertAlmostEqual(boundary["end"], 605.0, places=2)
            second = next(s for s in payload["segments"] if s["text"] == "第二块正常句")
            self.assertAlmostEqual(second["start"], 611.0, places=2)
            # 无重复：每句恰好一次
            self.assertEqual(len(texts), len(set(texts)))

            mtimes_run1 = _chunk_mtimes(out)
            self.assertEqual(len(mtimes_run1), 3)  # 1205s / 600s → 3 块

            # ---- 续跑：有效块不重切 ----
            run_pipeline(str(media), out, asr_backend=MockASR())
            self.assertEqual(_chunk_mtimes(out), mtimes_run1)
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")

            # ---- 参数变化：全部重切 ----
            run_pipeline(str(media), out, chunk_seconds=300, asr_backend=MockASR())
            mtimes_run3 = _chunk_mtimes(out)
            self.assertGreaterEqual(len(mtimes_run3), 5)  # 300s → 5 块（旧块保留为孤儿）
            self.assertNotEqual(mtimes_run3["chunk_0000.wav"], mtimes_run1["chunk_0000.wav"])
            sidecar = json.loads((out / "chunks" / "chunk_0000.json").read_text(encoding="utf-8"))
            self.assertEqual(sidecar["segmenter"]["chunk_seconds"], 300)
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")


if __name__ == "__main__":
    unittest.main()
