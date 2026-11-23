"""M1 自动化验收（docs/DESIGN.md v1.2 §6.1A）：合成 fixture + mock ASR 端到端。

fixture：ffmpeg 合成 1205s 16kHz 单声道 WAV（440Hz 背景音，595–607s 叠加
880Hz 标记音）。归一化与切片走真实 ffmpeg；ASR 为可控 mock——块 0 返回
597.5s 起的跨界句（完整版），块 1 返回其重叠带残缺版（应被信任区丢弃）。

验收点（§6.1A 期望：首跑 → 中断 → 续跑 → 参数变化重跑）：
1. 合并结果在 600s 边界无缺口、无重复（跨界句完整保留、残缺版丢弃）；
2. 中断用例（AR-01）：转写中途异常 → failed → resume，上游 mtime 不变、
   只补未完成块、最终 done；
3. 续跑不重切有效块（chunk mtime 不变）；
4. 参数变化触发全部重切（AR-02：新 plan 每个块的 sidecar 签名都失效）；
无 sentence_info 的回退块由 tests/test_asr_fallback.py 覆盖（CR-04）。

无 ffmpeg/ffprobe 时跳过（Fixture 属 Gate A 证据，评测环境需完全权限，
见 R2/R3-baseline §2 的临时目录说明）。
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from videosummary.deps import locate_tool
from videosummary.models import ChunkResult, Segment
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job

FFMPEG = locate_tool("ffmpeg")
FFPROBE = locate_tool("ffprobe")

DURATION = 1205.0  # 3 块：[0,600) [600,1200) [1200,1205]


def _segments_for(index: int) -> list[Segment]:
    """各块的固定句段（窗口相对时间）。"""
    if index == 0:
        return [
            Segment(100.0, 102.0, "第一块正常句"),
            Segment(597.5, 605.0, "记录边界句完整版"),  # 起点在信任区 [0,600)
        ]
    if index == 1:
        return [
            Segment(2.5, 10.0, "记录边界句残缺版"),  # 全局 597.5 → 应丢弃
            Segment(16.0, 18.0, "第二块正常句"),  # 全局 611.0 → 保留
        ]
    return [Segment(3.0, 5.0, "末尾句")]


def _result_for(index: int) -> ChunkResult:
    segs = _segments_for(index)
    return ChunkResult(text="".join(s.text for s in segs), segments=segs)


class MockASR:
    """可控 mock：按块返回固定句段，不做缓存。"""

    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        return [_result_for(plan.index) for plan, _path in chunks]

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return False  # mock 无缓存：每次都"重转"（成本为零）


class InterruptMockASR:
    """模拟中断的 mock：逐块写缓存，fail_at 指定的块起抛异常（模拟进程终止）。

    resume 时缓存命中的块直接返回，只转写缺失块；transcribed 记录实际转写的块序号。
    """

    def __init__(self, fail_at: int | None = None):
        self.fail_at = fail_at
        self.transcribed: list[int] = []

    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        asr_dir.mkdir(parents=True, exist_ok=True)
        results = []
        for plan, path in chunks:
            cache = asr_dir / f"{Path(path).stem}.json"
            if cache.exists():
                results.append(
                    ChunkResult.from_dict(json.loads(cache.read_text(encoding="utf-8")))
                )
                continue
            if self.fail_at is not None and plan.index >= self.fail_at:
                raise RuntimeError("simulated interruption")
            self.transcribed.append(plan.index)
            result = _result_for(plan.index)
            cache.write_text(
                json.dumps(result.to_dict(), ensure_ascii=False), encoding="utf-8"
            )
            results.append(result)
        return results

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return all(
            (asr_dir / f"{Path(path).stem}.json").exists() for _plan, path in chunks
        )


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


def _upstream_snapshot(out: Path) -> dict[str, tuple[int, float]]:
    files = [out / "audio.wav", *sorted((out / "chunks").glob("chunk_*.wav"))]
    return {p.name: (p.stat().st_size, p.stat().st_mtime) for p in files}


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

            # ---- 参数变化：全部重切（AR-02：逐块断言）----
            run_pipeline(str(media), out, chunk_seconds=300, asr_backend=MockASR())
            mtimes_run3 = _chunk_mtimes(out)
            self.assertEqual(len(mtimes_run3), 5)  # 新 plan 5 块（旧 3 块同名被覆盖重切）
            for name, mtime in mtimes_run1.items():
                self.assertNotEqual(mtimes_run3[name], mtime)  # 旧名块全部重切
            for i in range(5):
                self.assertIn(f"chunk_{i:04d}.wav", mtimes_run3)  # 新 plan 5 块齐全
                sidecar = json.loads(
                    (out / "chunks" / f"chunk_{i:04d}.json").read_text(encoding="utf-8")
                )
                self.assertEqual(sidecar["segmenter"]["chunk_seconds"], 300)  # 签名全部更新
            self.assertEqual(Job.load_existing(out).read()["stage"], "done")

    def test_interrupt_and_resume(self):
        """AR-01：首跑在块 1 中断（failed）→ resume 只补未完成块 → done。"""
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "fixture.wav"
            _make_fixture(media)
            out = Path(tmp) / "out"

            # ---- 首跑：块 0 转写完成，块 1 起中断 ----
            asr = InterruptMockASR(fail_at=1)
            with self.assertRaises(RuntimeError):
                run_pipeline(str(media), out, asr_backend=asr)
            job = Job.load_existing(out).read()
            self.assertEqual(job["stage"], "failed")
            self.assertIn("simulated interruption", job["error"])
            self.assertEqual(asr.transcribed, [0])  # 只完成块 0
            self.assertTrue((out / "asr" / "chunk_0000.json").exists())
            self.assertFalse((out / "asr" / "chunk_0001.json").exists())
            self.assertFalse((out / "transcript.txt").exists())

            upstream_before = _upstream_snapshot(out)

            # ---- 续跑：上游零重做，只补块 1/2 ----
            asr2 = InterruptMockASR()
            txt = run_pipeline(str(media), out, asr_backend=asr2)
            self.assertEqual(asr2.transcribed, [1, 2])  # 块 0 缓存命中，不重转
            self.assertEqual(_upstream_snapshot(out), upstream_before)  # 上游 mtime 不变
            job = Job.load_existing(out).read()
            self.assertEqual(job["stage"], "done")
            self.assertIsNone(job["error"])
            self.assertTrue(txt.exists())
            payload = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
            texts = [s["text"] for s in payload["segments"]]
            self.assertIn("记录边界句完整版", texts)  # 中断恢复后边界句仍完整
            self.assertNotIn("记录边界句残缺版", texts)


if __name__ == "__main__":
    unittest.main()
