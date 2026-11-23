"""可注入的假后端：让 pipeline 在不依赖 ffmpeg/FunASR 的情况下端到端跑通。

供 test_pipeline_resume.py / test_pipeline_guard.py 使用。
FakeAudioBackend 以 b"WAV" 魔数区分“有效/损坏”音频。
"""

from __future__ import annotations

from pathlib import Path

from videosummary.models import ChunkPlan, ChunkResult, Segment

WAV_MAGIC = b"WAV\x00"


class FakeAudioBackend:
    def probe_duration(self, path: Path) -> float:
        data = Path(path).read_bytes()
        if not data.startswith(WAV_MAGIC):
            raise RuntimeError("invalid data found when processing input")
        return 100.0

    def probe_ok(self, path: Path) -> bool:
        try:
            return self.probe_duration(path) > 0
        except Exception:
            return False

    def normalize(self, media: Path, audio: Path, *, force: bool = False) -> None:
        Path(audio).write_bytes(WAV_MAGIC + b"\x00" * 100)


class FakeSegmenter:
    def plan(self, duration: float) -> list[ChunkPlan]:
        return [ChunkPlan(0, 0.0, float(duration), 0.0, float(duration), "chunk_0000.wav")]

    def sidecar_matches(self, out_dir, plan, audio_duration, audio_hash) -> bool:
        return False  # 永远重切（假实现不做缓存）

    def materialize(self, audio: Path, plans: list[ChunkPlan], out_dir: Path) -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / plans[0].name
        path.write_bytes(Path(audio).read_bytes())  # 内容随源音频变化
        return [path]

    def merge(self, plans, results):
        return [seg for r in results for seg in r.segments]

    def signature(self) -> dict:
        return {"name": "fake"}


class FakeASRBackend:
    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        return [ChunkResult(text="你好世界", segments=[Segment(0.0, 1.0, "你好世界")])]

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return False
