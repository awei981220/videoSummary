# R1 Gate C 响应（编码方提交）

> 提交方：编码方（编码 Agent）
> 对应评审报告：`docs/review/records/R1-code-review.md`
> 代码基线：本地工作区（待提交）；设计基线：`docs/DESIGN.md` v1.1 @ `sha256:b416515c…`（DR-01 裁定：五个 Protocol，DR-03 裁定：M1 一律跳过摘要）

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| CR-01 | 接受并修改 | `docs/DESIGN.md` v1.1 §4.1.1：“chunks/：每块附带 sidecar（chunk_XXXX.json）…任一不匹配 → 重切该块”；“resume 一律使用 job.json 的 params” | `src/videosummary/storage/jobs.py:22,60-72`（params 持久化）；`src/videosummary/segment/fixed_overlap.py:31-42`（`_sidecar_valid`）、`98-109`（`sidecar_matches`）、`112-142`（materialize 校验+写 sidecar）；`src/videosummary/cli.py:61-77`（resume 读 params） | `python -m unittest discover -s tests`：`test_param_change_invalidates`（300s 首跑→600s 续跑旧块失效）等 24 用例全过 |
| CR-02 | 接受并修改 | v1.1 §4.1.1：“source 不同 → fail fast 报错退出，不得静默混用” | `src/videosummary/pipeline.py:62-72`（复用目录先校验 source） | `test_source_mismatch_fails_fast` / `test_same_source_accepted_and_params_updated` 通过 |
| CR-03 | 接受并修改 | `R-12`（pyproject 声明契约为 >=3.10）；选择“增加 tomli 回退”以保留 3.10 支持 | `src/videosummary/config.py:12-15`（try tomllib / except tomli）；`pyproject.toml:16`（`tomli>=2; python_version < '3.11'`） | 当前环境 3.14 走 tomllib 分支，`test_config.py` 3 用例通过；3.10 分支由条件依赖保证，无 3.10 解释器可现场验证（已声明为残留风险） |
| CR-04 | 接受并修改 | v1.1 §4.2：“回退段的时间必须夹取到该块信任区（起点 = trust_start，终点 = trust_end）” | `src/videosummary/asr/funasr_local.py:78-92`（`_normalize` 改用 plan 并夹取信任区） | `test_fallback_segment_of_nonfirst_chunk_survives_merge`：非首块无 sentence_info 文本保留、全局起点=600.0 |
| CR-05 | 接受并修改 | v1.1 §4.2：“Segmenter Protocol 包含四个方法——plan / materialize / merge / signature” | `src/videosummary/segment/base.py:11-32` | `python -m compileall -q src tests` 通过；`FixedOverlapSegmenter` 四方法齐备 |
| CR-06 | 接受并修改 | DR-01 已裁定：五个 Protocol 含 Audio（v1.1 §2） | `src/videosummary/audio/base.py:9-21`（新增 AudioBackend Protocol）；`src/videosummary/audio/ffmpeg.py:54-65`（FfmpegAudioBackend 实现）；`src/videosummary/pipeline.py:74`（pipeline 依赖接口实现） | compileall 通过；pipeline 经 `FfmpegAudioBackend` 调用 |
| CR-07 | 接受并修改 | v1.1 §4.1.1：“恢复语义 = 逐阶段校验产物，从第一个失效阶段继续；stage 只随实际执行的阶段推进，不回退” | `src/videosummary/pipeline.py:80-133`（起点检测 + 级联失效 + 按实际执行 set_stage）；`cli.py:61-77`（resume 恢复 params 含 summarize） | 起点检测依赖 sidecar/all_cached 校验，相关纯逻辑用例通过；真机续跑证据属 Gate A（AC-01）范围 |
| CR-08 | 接受并修改 | v1.1 §4.1.1：“临时后缀（.part/.ytdl/.tmp）不视为产物；校验失败删除重下” | `src/videosummary/ingest/ytdlp.py:22-45`（排除临时后缀 + probe_ok 校验 + 失败重下） | 纯逻辑部分（后缀过滤）经 `_is_media_file` 实现；下载路径需真实 yt-dlp，属 Gate A 证据范围 |
| CR-09 | 接受并修改 | v1.1 §6.1：自动化验收单 | 新增 `tests/test_jobs.py`（5）、`tests/test_segment_cache.py`（6）、`tests/test_asr_fallback.py`（2）、`tests/test_config.py`（3）、`tests/test_pipeline_guard.py`（2） | 24 用例全过（原 6 + 新增 18） |
| CR-10 | 接受并修改 | DR-03 已裁定：M1 一律跳过摘要（v1.1 §2） | `src/videosummary/pipeline.py:165-174`（不再调用 summarize()，按配置状态给出明确提示）；`README.md:25`（M1 行为写清） | compileall 通过；M1 不再出现 NotImplementedError → FAILED 路径 |

## 2. 不接受项的理由

无。CR-01–CR-10 全部接受并修改。

## 3. 修改摘要（本轮）

- **代码**：
  - `storage/jobs.py`：job.json 新增 `params` 持久化（`create`/`read_params`/`update_params`）。
  - `pipeline.py`：续跑起点检测（source→audio→chunks→asr 逐级校验 + 级联失效）、source 冲突 fail fast、M1 摘要跳过桩。
  - `segment/fixed_overlap.py`：chunk sidecar 写入与校验；`segment/base.py`：补 `merge`/`signature` 契约。
  - `asr/funasr_local.py`：回退段夹取信任区；`all_cached`/`_load_cache` 支持起点检测；`asr/base.py`：契约补 `all_cached`。
  - `audio/base.py`（新增）+ `audio/ffmpeg.py`：AudioBackend Protocol 与 ffmpeg 实现。
  - `ingest/ytdlp.py`：临时文件排除、产物可读性校验、损坏产物删除重下。
  - `config.py` + `pyproject.toml`：tomli 回退（Python 3.10）。
  - `cli.py`：resume 读取持久化 params。
  - `README.md`：摘要 M1 跳过行为写清。
- **兼容性**：旧版 job.json（无 params）可读（`read_params` 返回 `{}`）；旧 chunks 无 sidecar → 全部重切一次后自愈；`audio/ffmpeg.py` 模块级函数保留。
- **测试**：新增 5 个测试文件 18 个用例，共 24 用例。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（CR-01–CR-10，全部接受并修改）
- [x] 修改后有可复现命令与输出
- [x] 单元测试通过：`PYTHONPATH=src python -m unittest discover -s tests` → `Ran 24 tests … OK`（当前环境无 pytest，等效执行 unittest；pytest 下用例同样可运行）
- [x] 编译/静态检查：`python -m compileall -q src tests` 无错误
- [ ] 相关端到端/复现脚本：M1 自动化 fixture（合成音频 + mock ASR 端到端）尚未实现，属 v1.1 §6.1 定义的 M1 收尾工作，与 AC-01 一并提交
- [x] 非目标未被引入：`grep -i "diariz|speaker|translate|.srt|.vtt|cuda|concurrent|ThreadPool|asyncio" src/` 无命中；无新增第三方运行时依赖（tomli 为条件依赖且仅 <3.11）
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认

## 5. 残留事项（不阻断 Gate C，供 R2 复审参考）

1. **AC-01（Gate A Blocker）**：M1 自动化 fixture 与真实视频验收证据未提交；按 v1.1 §6.1 在 Gate A 启动前补齐。
2. **CR-03 的 3.10 分支**：本机无 Python 3.10 解释器，tomli 回退路径未真机验证（低风险：标准用法 + 条件依赖声明）。
3. **CR-08 的下载路径**：需真实 yt-dlp 环境验证，属 Gate A 证据范围。
