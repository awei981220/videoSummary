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

from ..audio.ffmpeg import content_hash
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
    def _normalize(raw: dict, plan: ChunkPlan) -> ChunkResult:
        text = _clean_text(raw.get("text", ""))
        segments: list[Segment] = []
        for seg in raw.get("sentence_info", []) or []:
            start_ms = float(seg.get("start", 0))
            end_ms = float(seg.get("end", start_ms))
            seg_text = _clean_text(seg.get("sentence") or seg.get("text", ""))
            if seg_text:
                segments.append(Segment(start_ms / 1000, end_ms / 1000, seg_text))
        if not segments and text:
            # 无句级时间戳的回退：夹取到信任区（docs/DESIGN.md §4.2），
            # 否则非首块的回退段起点会落在信任区外，被合并过滤整块丢弃（CR-04）
            window_duration = plan.window_end - plan.window_start
            start = max(0.0, plan.trust_start - plan.window_start)
            end = min(window_duration, plan.trust_end - plan.window_start)
            segments.append(Segment(start, max(end, start), text))
        return ChunkResult(text=text, segments=segments)

    def all_cached(
        self,
        chunks: list[tuple[ChunkPlan, Path]],
        asr_dir: Path,
        *,
        language: str | None = None,
        hotwords: list[str] | None = None,
    ) -> bool:
        """所有块的缓存是否都命中当前签名与块内容（续跑起点检测用，不加载模型）。"""
        signature = self._signature(language, hotwords)
        return all(self._load_cache(chunk_path, asr_dir, signature) is not None for _, chunk_path in chunks)

    @staticmethod
    def _load_cache(chunk_path: Path, asr_dir: Path, signature: dict) -> ChunkResult | None:
        """读取块缓存；签名或块内容哈希不一致即视为未命中（v1.2，DR-09/CR-11）。"""
        cache_file = asr_dir / f"{chunk_path.stem}.json"
        if not cache_file.exists():
            return None
        try:
            cached = ChunkResult.from_dict(json.loads(cache_file.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, TypeError):
            return None
        if cached.cache_signature != signature:
            return None
        if not chunk_path.exists() or cached.chunk_hash != content_hash(chunk_path):
            return None
        return cached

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
            cached = self._load_cache(chunk_path, asr_dir, signature)
            if cached is not None:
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
            result = self._normalize(raw, plan)
            result.chunk_hash = content_hash(chunk_path)
            result.cache_signature = signature
            cache_file.write_text(
                json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=_json_default),
                encoding="utf-8",
            )
            results.append(result)
        return results
