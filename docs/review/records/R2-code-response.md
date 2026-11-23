# R2 Gate C 响应（编码方提交）

> 提交方：编码方（编码 Agent）
> 对应评审报告：`docs/review/records/R2-code-review.md`
> 代码基线：本地工作区（待提交）；设计基线：`docs/DESIGN.md` v1.2 @ `sha256:f1a7ecc9…`

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| CR-11 | 接受并修改 | `docs/DESIGN.md` v1.2 §4.1.1 规则 4：“级联失效高于缓存复用……实现上以内容哈希保证”；规则 5 asr 项：“缓存签名 + 块内容哈希一致 → 复用” | `src/videosummary/asr/funasr_local.py:110-121`（`_load_cache` 校验块内容哈希）、`155`（转写后写入 chunk_hash）；`src/videosummary/models.py`（`ChunkResult.chunk_hash`）；`src/videosummary/audio/ffmpeg.py:44-51`（`content_hash`） | `tests/test_asr_cache.py`：`test_chunk_content_change_invalidates_cache`（R2 证据 asr_cache_stale.py 同场景，现在未命中）等 3 用例通过 |
| CR-12 | 接受并修改 | v1.2 §4.1.1 规则 5 chunks 项：“记录……源音频内容哈希、块自身可解码时长；复用前 probe 块自身，时长与 sidecar 一致且与窗口长度吻合” | `src/videosummary/segment/fixed_overlap.py:31-57`（`_sidecar_valid` 增加 audio_hash/chunk_duration）、`108-137`（`sidecar_matches` 现场 probe 块自身，probe 可注入）、`142-176`（materialize 写入新 sidecar 字段） | `tests/test_segment_cache.py`：`test_truncated_chunk_rejected`、`test_undecodable_chunk_rejected` 等 12 用例通过（R2 证据 sidecar_truncated_chunk.py 同场景，现在判失效） |
| CR-13 | 接受并修改 | v1.2 §4.1.1 规则 5 audio.wav 项：“probe 异常视为失效并重做归一化；归一化写临时文件后 os.replace” | `src/videosummary/pipeline.py:116-120`（probe 异常 → audio_ok=False）、`147-153`（force 重归一化）；`src/videosummary/audio/ffmpeg.py:54-72`（tmp + os.replace 原子写） | `tests/test_pipeline_resume.py::test_corrupt_audio_triggers_renormalize_not_failure`（R2 证据 invalid_audio_resume.py 同场景，现在恢复为 done）通过 |
| CR-14 | 接受并修改 | v1.1 §4.1.1：“source 不同 → fail fast”（同一文件不同写法不算“不同”） | `src/videosummary/pipeline.py:39-45`（`_normalize_source`：URL 原文、本地路径 resolve）、`82`（归一化后比较）、`60`（建档存归一化 source） | `tests/test_pipeline_guard.py::test_relative_and_absolute_path_treated_as_same_source` 通过 |

## 2. 不接受项的理由

无。CR-11–CR-14 全部接受并修改。

## 3. 修改摘要（本轮）

- **代码**：
  - `audio/ffmpeg.py`：新增 `content_hash`（SHA-256 流式）；`normalize` 改原子写（tmp + `os.replace`）。
  - `models.py`：`ChunkResult` 新增 `chunk_hash` 字段（向后兼容，缺省 `""`）。
  - `segment/fixed_overlap.py`：sidecar 增加 `audio_hash`（源音频内容）与 `chunk_duration`（块自身）；`sidecar_matches` 现场 probe 块自身，probe 可注入。
  - `asr/funasr_local.py`：`_load_cache`/`all_cached`/`transcribe` 纳入块内容哈希。
  - `pipeline.py`：`_normalize_source` 归一化比较；probe 异常按失效处理；重归一化 force；新增 `audio_backend`/`segmenter`/`asr_backend` 注入参数（落实 D-08 接口可替换，支撑测试与 AC-01 fixture）。
- **兼容性**：旧 sidecar（无 audio_hash/chunk_duration）→ 判失效重切一次后自愈；旧 ASR 缓存（无 chunk_hash）→ 未命中重转一次后自愈；行为只更安全，无破坏性变更。
- **测试**：新增 `test_asr_cache.py`（3）、`test_pipeline_resume.py`（3）、`fake_backends.py`（可注入假后端）；改写 `test_segment_cache.py`（12）、`test_pipeline_guard.py`（+1 CR-14 用例）。共 36 用例。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（CR-11–CR-14，全部接受并修改）
- [x] 修改后有可复现命令与输出
- [x] 单元测试通过：`PYTHONPATH=src python -m unittest discover -s tests` → `Ran 36 tests … OK`（本环境无 pytest；用例兼容 pytest）
- [x] 编译/静态检查：`python -m compileall -q src tests` 无错误
- [ ] 端到端/复现脚本：M1 自动化 fixture（§6.1A，合成音频 + 真实切片 + mock ASR）仍未提交；本轮已用注入式假后端覆盖续跑/恢复行为，真实 ffmpeg 切片路径待 Gate A
- [x] 非目标未被引入：无新增运行时依赖；未引入多用户/GPU/分离/字幕/翻译/云 ASR/并发
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认

## 5. 残留事项

1. **AC-01（Gate A Blocker）**：合成 fixture + 真实视频证据待提交；注入参数已就位，fixture 用例可直接复用 `tests/fake_backends.py` 的模式 + 真实 `FixedOverlapSegmenter`。
2. R2 复核中 CR-01/CR-07/CR-09 的 “OPEN（部分修复）” 状态，其剩余缺口即本轮 CR-11/12/13 与 AC-01；前者已修，后者见上。
