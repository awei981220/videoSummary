"""ASR 缓存键含块内容哈希（CR-11 回归：上游重切后旧转写不得复用）。"""

import json
import tempfile
import unittest
from pathlib import Path

from videosummary.asr.funasr_local import FunAsrLocalBackend
from videosummary.audio.ffmpeg import content_hash
from videosummary.models import ChunkResult


class TestChunkCacheKey(unittest.TestCase):
    def setUp(self):
        self.backend = FunAsrLocalBackend()
        self.signature = self.backend._signature(None, None)

    def _write_cache(self, asr_dir: Path, chunk: Path):
        cached = ChunkResult(
            text="OLD TRANSCRIPT",
            segments=[],
            cache_signature=self.signature,
            chunk_hash=content_hash(chunk),
        )
        (asr_dir / f"{chunk.stem}.json").write_text(
            json.dumps(cached.to_dict(), ensure_ascii=False), encoding="utf-8"
        )

    def test_unchanged_chunk_hits_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunk = Path(tmp) / "chunk_0000.wav"
            chunk.write_bytes(b"audio-content-v1")
            asr_dir = Path(tmp) / "asr"
            asr_dir.mkdir()
            self._write_cache(asr_dir, chunk)
            hit = self.backend._load_cache(chunk, asr_dir, self.signature)
            self.assertIsNotNone(hit)
            self.assertEqual(hit.text, "OLD TRANSCRIPT")

    def test_chunk_content_change_invalidates_cache(self):
        """CR-11 复现场景：新块内容 + 旧缓存 → 必须未命中（重转）。"""
        with tempfile.TemporaryDirectory() as tmp:
            chunk = Path(tmp) / "chunk_0000.wav"
            chunk.write_bytes(b"audio-content-v1")
            asr_dir = Path(tmp) / "asr"
            asr_dir.mkdir()
            self._write_cache(asr_dir, chunk)

            chunk.write_bytes(b"audio-content-v2")  # 上游重切，内容变化

            self.assertIsNone(self.backend._load_cache(chunk, asr_dir, self.signature))

    def test_missing_chunk_file_misses(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunk = Path(tmp) / "chunk_0000.wav"
            chunk.write_bytes(b"audio-content-v1")
            asr_dir = Path(tmp) / "asr"
            asr_dir.mkdir()
            self._write_cache(asr_dir, chunk)
            chunk.unlink()
            self.assertIsNone(self.backend._load_cache(chunk, asr_dir, self.signature))


if __name__ == "__main__":
    unittest.main()
