# R2 代码合规评审报告（Gate C）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `2f0ebbbb` 代码基线（`src/**`、`tests/**`、`README.md`、`pyproject.toml`） |
| 基线 | 34 个文件 SHA-256，见 `R2-baseline.md` |
| 轮次 | R2 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：3 个 Major（CR-11/12/13）、1 个 Minor（CR-14）；Gate A 仍有 Blocker AC-01 |

## 1. 评审范围与方法

- 复核 R1 的 CR-01–CR-10，并检查修改引入的回归。
- 运行完整测试（完全权限，仅执行测试）：`24 passed`；`compileall` 退出码 0。
- 额外复现三个续跑边界：截断块、ASR 缓存、损坏 `audio.wav`。
- 证据目录：`docs/review/records/evidence/r2/`。

> **环境说明**：同一 `pytest` 命令在默认 `workspace-write` 下为 `13 passed / 11 failed`，失败均为 `tempfile.TemporaryDirectory()` 在 Low 令牌下的 `PermissionError`，不是断言失败。完全权限下 24 个用例全部通过；该临时目录限制记入 `R2-baseline.md`，不作为代码缺陷。

## 2. 需求 → 实现追踪矩阵（R2）

| D-ID | 要求要点 | 实现位置 | 验证 | 结论 |
|---|---|---|---|---|
| D-01 | 逐字稿完整、句级时间戳 | `pipeline.py`、`transcript.py` | 单测；无真实 e2e | 部分（AC-01） |
| D-04 | 仅 FunASR 本地、接口抽象 | `asr/` | 静态检查；FunASR 未安装 | 部分 |
| D-05 | 600s+5s 重叠、信任区合并 | `segment/fixed_overlap.py` | 原有 6 测试 | 符合 |
| D-07 | 非目标未引入 | 依赖/代码 | 无越界 | 符合 |
| D-08 | 五 Protocol、分层 | `audio/base.py` 等 | CR-05/06 已闭合 | 符合 |
| D-09 | 状态机、params、续跑、级联失效 | `pipeline.py`、`jobs.py`、`fixed_overlap.py`、`funasr_local.py` | CR-11/12/13 | **不符合** |
| D-10 | 重叠算法、回退夹取 | `segment/`、`asr/funasr_local.py` | CR-04 已闭合；CR-12 影响块有效性 | 部分 |
| D-12 | 结构/测试 | 目录、`tests/` | 24 用例通过 | 部分（AC-01） |
| D-13 | M1 验收单 | 设计 §6；实现未提供 fixture | AC-01 未闭合 | 未验收 |

## 3. R1 发现复核

| R1 Finding | 状态 | 复核说明 |
|---|---|---|
| CR-01 续跑参数/旧块错配 | **OPEN（部分修复）** | `params` 已持久化（`jobs.py:22,60-72`），sidecar 已加入（`fixed_overlap.py:98-142`）；但 sidecar 不校验块自身音频（CR-12），且上游 `dirty` 不使 ASR 缓存失效（CR-11）。 |
| CR-02 复用目录 source 冲突 | `CLOSED` | `pipeline.py:61-71` fail fast；`test_jobs.py`/`test_pipeline_guard.py` 覆盖。相对/绝对路径归一化见 CR-14。 |
| CR-03 Python 3.10 tomllib | `CLOSED` | `config.py:12-15` tomli 回退；`pyproject.toml:16` 条件依赖。本机无 3.10，未真机验证（残留风险，不阻断）。 |
| CR-04 ASR 回退丢文本 | `CLOSED` | `funasr_local.py:76-92` 夹取信任区；`test_asr_fallback.py` 覆盖。 |
| CR-05 Segmenter 契约缺 merge | `CLOSED` | `segment/base.py:11-31` 四方法齐备。 |
| CR-06 缺 Audio Protocol | `CLOSED` | `audio/base.py:9-21`、`audio/ffmpeg.py:54-64`；pipeline 使用 `FfmpegAudioBackend`。 |
| CR-07 resume 状态/选项 | **OPEN（部分修复）** | 起点检测、params 恢复、按实际阶段 set_stage 已实现；损坏 `audio.wav` 仍未走重归一化（CR-13）。 |
| CR-08 yt-dlp 临时文件 | `CLOSED` | `ytdlp.py:21-34,52-77` 排除临时后缀并 probe；真实下载路径待 Gate A。 |
| CR-09 测试覆盖 | **OPEN（部分修复）** | 新增 5 个测试文件，24 用例通过；仍无 M1 端到端 fixture（AC-01）。 |
| CR-10 M1 摘要误失败 | `CLOSED` | `pipeline.py:165-174` M1 跳过并提示；README:25 同步。 |

## 4. 新发现

### CR-11 [Major] 上游 `dirty` 不使 ASR 缓存失效，重切/重归一化后可能复用旧转写

- **依据**：`D-09`（`docs/DESIGN.md:108` 原句“一旦某阶段失效，其下游阶段强制重跑（级联失效）”）；`D-01`（`docs/DESIGN.md:6-9` 逐字稿）。
- **观察**：
  1. `pipeline.py:111` 定义 `dirty`；下载/归一化（119/130）、分块失效（137）会把它置 `True`。
  2. 但 `transcribe` 调用（`pipeline.py:145-147`）没有接收 `dirty`/`force`；`FunAsrLocalBackend.transcribe` 仍按文件名和签名查缓存（`funasr_local.py:130`），`_load_cache` 只比较 `cache_signature`（`funasr_local.py:107-115`）。
  3. 缓存签名（`funasr_local.py:65-73`）只有 backend/model/language/hotwords/segmenter，**没有块内容/块时长/音频哈希**；当音频内容变化、但 `segmenter` 签名不变时，重切后的同名块仍命中旧缓存。
  4. 复现：`docs/review/records/evidence/r2/asr_cache_stale.py` 在“新块内容 + 旧缓存”下返回 `OLD TRANSCRIPT FROM PREVIOUS AUDIO`，没有加载模型。
- **影响**：上游已失效并重切，下游仍复用旧转写，逐字稿会与新音频错位；违反“级联失效”，也可能静默产出错误文本。
- **请求动作**：上游 `dirty` 时向下游传 `force`/`use_cache=False`，或把块内容哈希/块时长纳入 ASR 缓存键；补“音频变化 → 重切 → 必须重转”的测试。
- **状态**：`OPEN`

### CR-12 [Major] chunk sidecar 只校验大小与源音频时长，截断/损坏块会被判为有效并复用

- **依据**：`D-09`（`docs/DESIGN.md:109-112` 原句“chunks/：每块附带 sidecar … 音频时长；任一不匹配 → 重切该块”）；`D-10`（`docs/DESIGN.md:116-135` 重叠分块与 Segmenter 契约）。
- **观察**：
  1. `fixed_overlap.py:114` `duration = probe_duration(audio)` 取的是**源音频**时长；`materialize` 在 `fixed_overlap.py:134-142` 把它写进每个 sidecar 的 `audio_duration`。
  2. `sidecar_matches`（`fixed_overlap.py:98-110`）只检查：块存在、大小 > 44 字节、sidecar 的签名/窗口/`audio_duration` 与源音频一致；**没有校验块自身时长、可解码性或哈希**。
  3. 复现：`docs/review/records/evidence/r2/sidecar_truncated_chunk.py` 用 100 字节非音频文件 + 匹配 sidecar，得到 `sidecar_matches: True`。
- **影响**：ffmpeg 被中断、磁盘截断、复制不完整时，损坏块仍被当作有效产物传给 ASR；轻则识别失败，重则产出垃圾文本，且不会触发重切。
- **请求动作**：sidecar 记录**块自身**可解码时长（或块内容哈希）；复用前用 `ffprobe`/哈希校验；不匹配则重切。补“截断块必须重切”的测试。
- **状态**：`OPEN`

### CR-13 [Major] `audio.wav` 损坏时 probe 异常直接 FAILED，没有从失效阶段重做归一化

- **依据**：`D-09`（`docs/DESIGN.md:108` 原句“从第一个失效阶段继续；一旦某阶段失效，其下游阶段强制重跑”）；`docs/DESIGN.md:111` 原句“audio.wav：存在且可探测时长 > 0 → 复用”。
- **观察**：
  1. `pipeline.py:98` `duration = audio_backend.probe_duration(audio) if audio.exists() else 0.0` 没有异常处理。
  2. `audio.wav` 损坏（例如 normalize 被中断留下半写文件）时，`probe_duration` 抛 `CalledProcessError`，被 `pipeline.py:190-192` 捕获并置 `FAILED`；不会进入 `NORMALIZING` 重新生成。
  3. 复现：`docs/review/records/evidence/r2/invalid_audio_resume.py` 得到 `job stage: failed`，`audio.wav` 仍是 `b'not a wav fi'`。
- **影响**：一次中断的归一化会让任务永久失败，必须人工删文件；违反 M1 断点续跑和“失效阶段重跑”的契约。
- **请求动作**：probe 异常视为 `audio_ok=False`，强制重做 normalize；最好把 `audio.wav` 写入临时文件后 `os.replace`，避免半写产物。
- **状态**：`OPEN`

### CR-14 [Minor] source 冲突按原始字符串比较，同一本地文件的不同写法会误报

- **依据**：`D-09`（`docs/DESIGN.md:107` 原句“source 不同 → fail fast”）。
- **观察**：`pipeline.py:64` 直接比较 `existing_source != source`。`v2s run .\video.mp4 -o out` 与 `v2s run D:\...\video.mp4 -o out` 指向同一文件，但字符串不同，会被判为“来源不同”而拒绝。
- **影响**：同一任务目录的 `run` 复用会误失败；不影响 `resume`（resume 使用 job.json 的原始字符串）。
- **请求动作**：本地文件路径在比较前 `resolve()`（URL 可保留原文）；补路径归一化测试。
- **状态**：`OPEN`（Minor，非阻断）

## 5. 验收影响（Gate A 预检）

### AC-01 [Blocker] M1 端到端验收证据仍未提交

- **依据**：`D-13`（`docs/DESIGN.md:198-212` M1 验收单）；`R1-code-response.md:47`（“M1 自动化 fixture 尚未实现”）。
- **观察**：
  - 仓库内没有 §6.1 描述的 1205s 合成 fixture + mock ASR 端到端用例；现有 24 个测试都是单元/纯逻辑测试。
  - 没有 B 站视频 URL、运行日志、`job.json`/`run.json`/`transcript.txt` 的 590–610s 片段。
  - 本轮环境 FunASR 未安装，无法执行真实转写。
- **影响**：Gate A 不能启动；M1 不能宣布完成。
- **请求动作**：按 §6.1 提交自动化 fixture 与真实视频验收证据；测试临时目录需在沙箱策略下可复现（见 `R2-baseline.md` §2.2）。
- **状态**：`OPEN`（Gate A Blocker）

## 6. 通过项

- CR-02/03/04/05/06/08/10 的核心修改成立；`audio/base.py`、Segmenter 四方法、M1 摘要跳过均已落地。
- 24 个测试在完全权限下全部通过；`compileall` 通过；未发现非目标越界。
- `params` 持久化、source 冲突 fail fast、回退段夹取信任区均有代码与测试支撑。

## 7. 结论与下一动作

- 阻断项统计（Gate C）：Blocker 0，Major 3（CR-11/12/13），Minor 1（CR-14），Advisory 0；Gate A 另有 Blocker 1（AC-01）。
- 结论：**`CHANGES_REQUIRED`（不通过）**。
- 下一动作：
  1. 编码方提交 `docs/review/records/R2-code-response.md`，逐条响应 CR-11–CR-14；
  2. 修复重点：级联失效需真正使 ASR 缓存失效；sidecar 需校验块自身；损坏 `audio.wav` 需重归一化；
  3. 同步把 DR-09 的文字澄清写入 `docs/DESIGN.md` v1.2（与 R3 一起提交）；
  4. 补 AC-01 的 M1 fixture 与真实视频证据；重新冻结基线，进入 R3。
- 若 R3 仍不通过：按 `R-06`/`R-07` 输出 `DIVERGENCE-code-20261123.md`，状态 `AWAITING_HUMAN`，不再自动进入第 4 轮。

## 8. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| R1 | 2026-11-23 | 28 文件哈希 | 不通过 | 0 / 4 | 编码方修复 |
| R2 | 2026-11-23 | `2f0ebbbb` + 34 文件哈希 | 不通过 | 0 / 3（Gate C）；Gate A 1 Blocker | 修 CR-11/12/13，进入 R3 |
