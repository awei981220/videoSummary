# R2 复现证据

三个脚本针对 R2 复核中发现的续跑级联问题。运行前在工作区根目录设置 `PYTHONPATH=src`。

| 脚本 | 证明 | 预期 |
|---|---|---|
| `sidecar_truncated_chunk.py` | sidecar 只校验块大小与源音频时长，不校验块自身可解码性 | `sidecar_matches: True` |
| `asr_cache_stale.py` | ASR 缓存只按文件名/签名命中，不校验块内容 | 返回 `OLD TRANSCRIPT...` |
| `invalid_audio_resume.py` | `audio.wav` 损坏时 probe 异常直接 FAILED，未重做 normalize | `job stage: failed` |

运行：

```powershell
$env:PYTHONPATH='src'
python docs/review/records/evidence/r2/sidecar_truncated_chunk.py
python docs/review/records/evidence/r2/asr_cache_stale.py
python docs/review/records/evidence/r2/invalid_audio_resume.py
```

说明：这些脚本只写 `docs/review/records/evidence/r2/work-*`，不修改产品代码。`invalid_audio_resume.py` 需要 ffprobe 可用；若工具缺失，错误会不同，但仍能证明没有进入重归一化。
