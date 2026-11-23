"""FunASR 本地后端：SenseVoiceSmall + fsmn-vad + ct-punc，CPU 可跑。

三模型协作（一次 generate 内部串联）：
- fsmn-vad：语音活动检测，切掉静音、把长输入切成 ≤30s 句段
- SenseVoiceSmall：234M 非自回归识别模型，并行输出（实测 RTF≈0.04）
- ct-punc：标点恢复，提供句边界 → 句级时间戳生效

缓存签名包含分块器参数：换了分块策略，旧缓存自动作废重转。
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ..models import ChunkPlan, ChunkResult, Segment

DEFAULT_MODEL = "iic/SenseVoiceSmall"
DEFAULT_VAD_MODEL = "fsmn-vad"
DEFAULT_PUNC_MODEL = "ct-punc"


def _clean_text(text: str) -> str:
    """剥掉 SenseVoice 输出的元标签，如 <|zh|><|HAPPY|><|Speech|>。"""
    return re.sub(r"<\|[^|]*\|>", "", text).strip()


def _json_default(value):
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


class FunAsrLocalBackend:
    def __init__(self, model: str = DEFAULT_MODEL, segmenter_signature: dict | None = None):
        self.model_name = model
        self._segmenter_signature = segmenter_signature or {}
        self._model = None  # 惰性加载：首次识别时才装载模型

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        try:
            from funasr import AutoModel
        except ImportError as exc:
            raise RuntimeError(
                "当前 Python 环境缺少 FunASR。请用装有 funasr/torch 的解释器运行"
                "（MVP 阶段复用 ~/.cache/video-to-summary/venv）"
            ) from exc
        self._model = AutoModel(
            model=self.model_name,
            vad_model=DEFAULT_VAD_MODEL,
            vad_kwargs={"max_single_segment_time": 30000},
            punc_model=DEFAULT_PUNC_MODEL,
            device="cpu",
            hub="ms",
            disable_update=True,
        )
        return self._model

    def _signature(self, language: str | None, hotwords: list[str] | None) -> dict:
        return {
            "backend": "funasr",
            "model": self.model_name,
            "language": language or "auto",
            "hotwords": hotwords,
            "segmenter": self._segmenter_signature,
            "format": 2,
        }

    @staticmethod
    def _normalize(raw: dict, window_duration: float) -> ChunkResult:
        text = _clean_text(raw.get("text", ""))
        segments: list[Segment] = []
        for seg in raw.get("sentence_info", []) or []:
            start_ms = float(seg.get("start", 0))
            end_ms = float(seg.get("end", start_ms))
            seg_text = _clean_text(seg.get("sentence") or seg.get("text", ""))
            if seg_text:
                segments.append(Segment(start_ms / 1000, end_ms / 1000, seg_text))
        if not segments and text:
            segments.append(Segment(0.0, window_duration, text))
        return ChunkResult(text=text, segments=segments)

    def transcribe(
        self,
        chunks: list[tuple[ChunkPlan, Path]],
        asr_dir: Path,
        *,
        language: str | None = None,
        hotwords: list[str] | None = None,
    ) -> list[ChunkResult]:
        asr_dir.mkdir(parents=True, exist_ok=True)
        signature = self._signature(language, hotwords)
        results: list[ChunkResult] = []
        for plan, chunk_path in chunks:
            cache_file = asr_dir / f"{chunk_path.stem}.json"
            if cache_file.exists():
                cached = ChunkResult.from_dict(json.loads(cache_file.read_text(encoding="utf-8")))
                if cached.cache_signature == signature:
                    results.append(cached)
                    continue
            model = self._ensure_model()
            kwargs: dict = {
                "input": str(chunk_path),
                "batch_size": 1,
                "sentence_timestamp": True,
                "output_timestamp": True,
                "return_time_stamps": True,
            }
            if language:
                kwargs["language"] = language
            if hotwords:
                kwargs["hotwords"] = hotwords
            generated = model.generate(**kwargs)
            raw = generated[0] if generated else {}
            result = self._normalize(raw, plan.window_end - plan.window_start)
            result.cache_signature = signature
            cache_file.write_text(
                json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=_json_default),
                encoding="utf-8",
            )
            results.append(result)
        return results
