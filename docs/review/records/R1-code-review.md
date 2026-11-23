# R1 代码合规评审报告（Gate C）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M1 代码基线（`src/**`、`tests/**`、配置） |
| 基线 | 见 `docs/review/records/R1-baseline.md`（28 个文件 SHA-256） |
| 轮次 | R1 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、5 个 Minor、1 个 Advisory；Gate A 另有 1 个 Blocker（AC-01） |

## 1. 评审范围与方法

- 覆盖 M1 相关条目：`D-01`、`D-04`、`D-05`、`D-07`、`D-08`、`D-09`、`D-10`、`D-12`、`D-13`、`D-17`；M2–M4 条目只做“是否越界/是否伪装完成”的检查。
- 方法：逐文件阅读（`src` 下 24 个 `.py` + 1 个测试文件）；运行 `pytest`/`unittest`；对续跑与 ASR 回退做最小复现；对照 `docs/review/REQUIREMENTS.md` 建立追踪矩阵。
- 复现证据：`docs/review/records/evidence/`。

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
......                                                                   [100%]
6 passed in 0.02s
```

## 2. 需求 → 实现追踪矩阵（M1）

| D-ID | 要求要点 | 实现位置 | 测试/证据 | 结论 |
|---|---|---|---|---|
| D-01 | URL/本地输入、逐字稿、本地转写、仅摘要出网 | `ingest/`、`pipeline.py`、`transcript.py` | 静态检查；无端到端 | 部分（缺 e2e） |
| D-04 | 仅 FunASR 本地、接口抽象 | `asr/funasr_local.py`、`asr/base.py` | 静态检查；FunASR 未安装 | 部分（缺运行证据） |
| D-05 | 600s + 5s 重叠、合并丢边缘 | `segment/fixed_overlap.py` | 6 个单测通过 | 符合（纯逻辑） |
| D-07 | 非目标未被引入 | 依赖与代码路径 | 见 §3 | 符合 |
| D-08 | 分层与接口 | `segment/base.py`、`asr/base.py`、`ingest/base.py`、`summarize/base.py` | `CR-05`、`CR-06` | 部分 |
| D-09 | `job.json` 状态机、原子更新、续跑 | `storage/jobs.py`、`pipeline.py` | `CR-01`、`CR-02`、`CR-07` | 部分 |
| D-10 | 重叠算法 | `segment/fixed_overlap.py` | 单测 + `CR-04` | 部分 |
| D-12 | 结构与纯逻辑测试 | 目录树、`tests/` | 仅 1 个测试文件 | 部分 |
| D-13 | M1 四阶段/重叠/FunASR/续跑 + 边界验收 | `pipeline.py` | 无端到端；`AC-01` | 未验收 |
| D-17 | 依赖引导、长文、双平台 | `deps.py`、`funasr_local.py` | 静态检查；无引导逻辑 | 部分（M3） |

## 3. 非目标检查（`R-11`）

| 非目标 | 是否出现 | 证据 |
|---|---|---|
| Web 多用户 | 否 | 无 Web 服务/鉴权代码（M4 未实现） |
| GPU 加速 | 否 | `funasr_local.py:59` `device="cpu"`；无 CUDA 依赖 |
| 说话人分离 | 否 | 无 diarization 代码/依赖 |
| 字幕导出（SRT/VTT） | 否 | 无导出实现 |
| 翻译 | 否 | 无翻译调用 |
| 云 ASR | 否 | 仅 `FunAsrLocalBackend`；无云 SDK |
| 任务多并发 | 否 | `pipeline.py` 串行执行；无并发调度 |

结论：未发现非目标越界。

## 4. 发现（Findings）

### CR-01 [Major] 续跑不持久化运行参数，分块缓存仅按文件名/大小复用，导致旧块错配、逐字稿出现缺口

- **依据**：`D-09`（`docs/DESIGN.md:46-58` 任务模型与“非终态任务可从最后完成的阶段恢复”）；`D-10`（`docs/DESIGN.md:60-72` 600s/5s 与信任区合并）；`D-13`（`docs/DESIGN.md:105` M1 含“断点续跑”）。
- **观察**：
  1. `job.json` 只保存 `source`、`stage`、`progress`、`error`、时间戳（`src/videosummary/storage/jobs.py:28-38`）；没有 `chunk_seconds`/`overlap_seconds`/`language`/`hotwords`/`summarize`。
  2. `resume` 只接收输出目录（`src/videosummary/cli.py:58-63`）；`run_pipeline` 用默认 `chunk_seconds=600`、`overlap_seconds=5` 重新计算分块计划（`src/videosummary/pipeline.py:42-43, 69-72`）。
  3. `materialize` 的复用条件是“目标文件存在且大小 > 44 字节”（`src/videosummary/segment/fixed_overlap.py:84-85`），不校验计划窗口、时长、分块器签名。
  4. 复现：先用 300s 块生成 6 个 `chunk_*.wav`，再以默认 600s 计划调用 `materialize`；结果 `slice_calls: 0`，直接返回旧的 3 个文件（`docs/review/records/evidence/cr01_stale_chunk.py`）。
  5. 此时计划信任区为 `[0,600)`、`[600,1200)`、`[1200,1800)`，而旧块音频只覆盖约 `[0,305)`、`[295,605)`、`[595,905)`：大量句段落在“无音频的信任区”里，逐字稿会缺段。
  6. ASR 缓存签名包含分块器参数（`src/videosummary/asr/funasr_local.py:65-73`），但它在**选错块之后**才参与缓存判断；缓存未命中只会重转错误音频，不会重新切块。
- **影响**：续跑或参数变化后，`transcript.txt` 可能静默缺失大段内容；M1 的“断点续跑”与“600s 边界完整”都无法保证。
- **请求动作**：
  - 把运行参数写入 `job.json`（或独立 `run.json`），`resume` 读取而不是用默认值；
  - 分块缓存键至少包含 `segmenter` 签名、`window_start`、`window_end`、音频时长/哈希；或为每块写 sidecar 元数据并在复用前校验；
  - 复用旧块前用 `ffprobe`/时长校验，不满足则重切；
  - 增加“300s 首跑 → 600s 续跑”的回归测试与证据。
- **状态**：`OPEN`

### CR-02 [Major] 复用已有输出目录时 `job.json` 的 `source` 不校验/不更新，`resume` 可能跑错视频

- **依据**：`D-09`（`docs/DESIGN.md:46-58` `job.json` 是任务状态与元数据的事实源）。
- **观察**：
  1. `run_pipeline` 只要 `output/job.json` 存在就 `Job.load_existing`，否则 `Job.create`（`src/videosummary/pipeline.py:51`）。
  2. `Job.create` 只在创建时写 `source`（`src/videosummary/storage/jobs.py:28-38`）；之后没有任何代码更新 `source`；`load_existing` 只校验 JSON 可解析（`src/videosummary/storage/jobs.py:41-48`）。
  3. 场景：`v2s run A -o out` 创建 `source=A`；再 `v2s run B -o out`，`job.json` 仍是 `source=A`，但产物已经来自 B；随后 `v2s resume out` 读 `source=A`（`src/videosummary/cli.py:59-63`），重新处理 A，和 `out/` 里 B 的产物混在一起。
  4. 复现：`docs/review/records/evidence/cr02_job_params.py` 显示 `job.json` 键只有 `['created_at','error','id','progress','source','stage','updated_at']`，`load_existing` 后 `source` 保持原值。
- **影响**：用户可能拿到“B 的目录里混着 A 的逐字稿”或在 `resume` 时处理错误视频；任务记录与产物不再一致，违反“文件系统即数据库”的前提。
- **请求动作**：`run` 遇到已存在 `job.json` 时比较 `source`；不一致则 fail fast 或分配新 job 目录，不得静默复用；`resume` 始终以 `job.json` 的 `source` 为准；增加对应测试。
- **状态**：`OPEN`

### CR-03 [Major] `tomllib` 需要 Python 3.11+，但项目声明 `requires-python >=3.10`

- **依据**：`R-12`（`pyproject.toml` 声明的 Python 范围是已敲定契约）；`pyproject.toml:10` 原句 `requires-python = ">=3.10"`；`D-15`（`docs/DESIGN.md:107` `v2s run` 一条命令可用）。
- **观察**：`src/videosummary/config.py:9` 直接 `import tomllib`。`tomllib` 自 Python 3.11 起进入标准库（PEP 680）；3.10 没有该模块。当前环境是 3.14，所以测试通过，掩盖了声明范围内的失败。
- **影响**：在 3.10 上 `pip install` 可以成功，但 `v2s`/`import videosummary.cli` 会立刻 `ModuleNotFoundError`；声明的支持范围与实际不符。
- **请求动作**：二选一——把 `requires-python` 提到 `>=3.11`，或增加 `tomli` 回退并声明 `tomli; python_version < "3.11"`；补一个 3.10/3.11 的安装/导入检查。
- **状态**：`OPEN`

### CR-04 [Major] ASR 无 `sentence_info` 时回退段起点为块内 0，非首块整块文本被信任区过滤丢弃

- **依据**：`D-01`（`docs/DESIGN.md:6-9` 逐字稿）；`D-10`（`docs/DESIGN.md:60-72` 合并只采纳全局起点落在信任区的句段）。
- **观察**：
  1. `_normalize` 在 `sentence_info` 为空但 `text` 非空时，构造 `Segment(0.0, window_duration, text)`（`src/videosummary/asr/funasr_local.py:85-87`）。
  2. 合并时 `global_start = seg.start + plan.window_start`，再按 `trust_start <= global_start < trust_end` 过滤（`src/videosummary/segment/fixed_overlap.py:61-64`）。
  3. 对第 2 块：`window_start=595`、`trust_start=600`，回退段全局起点 595，落在信任区外 → 整块文本被丢弃。复现：`docs/review/records/evidence/cr04_fallback_drop.py` 输出 `merged: []`、`text dropped: True`。
- **影响**：当 FunASR 返回文本但没有 `sentence_info`（例如 VAD/标点模型未给出句级时间、短音频、后端版本差异）时，非首块的整段转写会**静默丢失**；这直接违反“逐字稿完整”。
- **请求动作**：回退段的基准时间应取 `trust_start`（或按 VAD 切分/夹取到信任区），不能把块内 0 直接映射到窗口起点；补“无 sentence_info 的非首块”测试。
- **状态**：`OPEN`

### CR-05 [Minor] `Segmenter` Protocol 未声明 `merge`/`signature`，Pipeline 依赖了未声明的方法

- **依据**：`D-08`（`docs/DESIGN.md:27-42` 接口抽象）；`D-10`（`docs/DESIGN.md:72` “Segmenter 接口保留”）。
- **观察**：`src/videosummary/segment/base.py:11-20` 只声明 `plan` 与 `materialize`；`src/videosummary/pipeline.py:84` 调用 `segmenter.merge(...)`，`pipeline.py:76, 92` 调用 `segmenter.signature()`。协议没有覆盖 Pipeline 实际依赖的契约。
- **影响**：替换 Segmenter 实现时，静态检查无法发现缺方法，运行期才 `AttributeError`；“接口保留、便于扩展”落空。
- **请求动作**：把 `merge`、`signature` 纳入 `Segmenter` Protocol（或明确它们属于具体实现、Pipeline 不依赖），并让测试按接口契约编写。
- **状态**：`OPEN`

### CR-06 [Minor] 缺少 Audio Protocol，与 `D-08` 的“Audio 接口”不一致（挂起，待 DR-01）

- **依据**：`D-08`（`docs/DESIGN.md:39-41` 四个 Protocol 含 Audio）；`D-12`（`docs/DESIGN.md:92` 结构树只列 `audio/ffmpeg.py`）。
- **观察**：`src/videosummary/audio/ffmpeg.py` 只有 `probe_duration`/`normalize` 两个函数，没有 `base.py` 或 Protocol；架构却把 Audio 列为四个接口之一。
- **影响**：接口清单与实现不一致；但设计原文本身存在矛盾（`DR-01`），所以本项**不单独作为代码缺陷判定**，等设计裁定后再定。
- **请求动作**：按 `DR-01` 的结论执行：要么新增 Audio Protocol，要么从设计接口清单移除 Audio。
- **状态**：`OPEN`（blocked by `DR-01`）

### CR-07 [Minor] `resume` 回退阶段状态且不保留 `--no-summary` 等运行选项

- **依据**：`D-09`（`docs/DESIGN.md:56` “非终态任务可从最后完成的阶段恢复”）。
- **观察**：`run_pipeline` 无论从哪个阶段续跑，都会依次 `set_stage(DOWNLOADING)`、`NORMALIZING`、`SEGMENTING`、`TRANSCRIBING`（`src/videosummary/pipeline.py:53-70`）；`job.json` 的 `stage` 会从上次阶段倒退。`resume` 没有参数（`src/videosummary/cli.py:58-63`），`summarize` 使用默认 `True`（`src/videosummary/pipeline.py:44`），原先 `--no-summary` 的任务在续跑时可能尝试摘要。
- **影响**：状态机/ SSE（M4）会显示错误阶段；“从最后完成阶段恢复”没有按状态实现，而是靠产物幂等；运行语义不稳定。
- **请求动作**：持久化阶段与选项；`resume` 从上次阶段开始（或明确“幂等重跑但状态不回退”）；补 `--no-summary` 续跑测试。
- **状态**：`OPEN`

### CR-08 [Minor] yt-dlp 续跑可能把 `.part`/临时文件当作已完成媒体

- **依据**：`D-01`（`docs/DESIGN.md:6-9` URL 接入）；`D-13`（`docs/DESIGN.md:105` 续跑）。
- **观察**：`YtDlpIngester.fetch` 用 `source_dir.glob("source.*")` 排除 `.json` 后直接取第一个（`src/videosummary/ingest/ytdlp.py:24-27`）；下载失败时的 `source.*.part`/`.ytdl` 也满足该条件，会被当成媒体返回；备选列表同样只排除 `.json`（`ytdlp.py:39-44`）。没有 `ffprobe`/时长/完整性校验。
- **影响**：下载中断后再次运行，可能不再重新下载，而是在归一化阶段失败（任务 FAILED）或处理不完整文件；与“断点续跑”目标不符。
- **请求动作**：排除 `.part`/`.ytdl`/`.temp` 等临时后缀；优先使用 `--print after_move:filepath` 的结果或 info json 的最终路径；复用前做可读性/时长校验。
- **状态**：`OPEN`

### CR-09 [Minor] 测试仅覆盖重叠分块纯逻辑，续跑/缓存/回退路径无回归保护

- **依据**：`D-13`（`docs/DESIGN.md:105` M1 验收）；`D-12`（`docs/DESIGN.md:98` “tests/ 纯逻辑单测”）。
- **观察**：`tests/` 只有 `test_fixed_overlap.py`，6 个用例（计划、信任区、边界合并、排序、非法参数）；没有 `storage/jobs`、`pipeline` 参数持久化、ASR 回退、缓存失效的测试；也没有真实边界音频的端到端证据（见 `AC-01`）。
- **影响**：`CR-01`/`CR-02`/`CR-04` 都是“改一处就回归”的路径，当前测试无法发现；M1 验收缺少可复现证据。
- **请求动作**：补纯逻辑测试（回退段、缓存键、job 参数读写、source 不一致）；端到端证据按 `AC-01` 提交。
- **状态**：`OPEN`

### CR-10 [Advisory] M1 配置 LLM 时以 `NotImplementedError` 失败，README 暗示“配置后可用”

- **依据**：`D-14`（`docs/DESIGN.md:106` 摘要属 M2）；`D-03`（`docs/DESIGN.md:16`）；`README.md:14-25`（“留空则跳过摘要阶段，只产出逐字稿”）。
- **观察**：`OpenAICompatSummarizer.summarize` 在已配置时直接 `raise NotImplementedError("M2 实现：map-reduce 摘要")`（`src/videosummary/summarize/openai_compat.py:28-29`）；`pipeline` 不捕获，任务被标记 `FAILED`（`src/videosummary/pipeline.py:101-105, 122-124`）。README 只说明“留空跳过”，容易让用户以为“填了就能用”。
- **影响**：这是 M2 计划内未实现，不是 M1 缺陷；但用户会得到不明确的失败，且 README 表述与行为不一致。
- **请求动作**：在 M1 给出明确提示（如“M1 未实现摘要，请使用 `--no-summary` 或等待 M2”），并修正 README；不要把它伪装成“已实现”。本项不阻断 M1。
- **状态**：`OPEN`（Advisory，非阻断）

## 5. 验收影响（Gate A 预检）

### AC-01 [Blocker] M1 验收标准没有可复现证据

- **依据**：`D-13`（`docs/DESIGN.md:105` 原句“B 站测试视频重跑，600s 边界‘记录’二字完整保留”）。
- **观察**：
  - 仓库内没有测试视频 URL/本地 fixture、没有 `job.json`/`run.json`/`transcript.txt` 运行产物、没有 590–610s 的期望片段；
  - 当前解释器未安装 FunASR（`import funasr` → `ModuleNotFoundError`），ffmpeg/ffprobe/yt-dlp 只在旧缓存 `~/.cache/video-to-summary/bin`，本轮无法执行端到端；
  - 现有测试只有 6 个纯逻辑用例，不能替代 M1 验收。
- **影响**：Gate A 无法启动；“600s 边界完整”无法判定。即使代码门通过，也不能宣布 M1 完成。
- **请求动作**：提交可复现验收证据：测试视频 URL 或 fixture、完整命令、环境版本、`job.json`/`run.json`、`transcript.txt` 590–610s 片段、重跑前后对比；证据放入 `docs/review/records/evidence/`。若使用 B 站视频，注明 URL 与获取时间。
- **状态**：`OPEN`（Gate A Blocker）

## 6. 通过项（供编码方保留）

- `D-05`/`D-10` 的纯逻辑实现与单测：`FixedOverlapSegmenter.plan/merge` 覆盖了名义区间、首尾块单侧扩展、信任区拼接、边界句归属；6 个用例通过。
- `D-09` 的原子写：`jobs.py:63-66` 使用临时文件 + `os.replace`，方向正确。
- `D-04` 的本地 ASR 骨架：`funasr_local.py` 使用 SenseVoiceSmall、fsmn-vad、ct-punc，`device="cpu"`，缓存签名包含后端/语言/热词/分块器参数，方向正确（但缺运行证据）。
- `D-07` 非目标未被引入。
- `D-12` 模块划分与结构树基本一致（除 Audio 接口与 `prompts/` 未实现）。

## 7. 结论与下一动作

- 阻断项统计：Blocker 0（Gate C）、Major 4（CR-01/02/03/04）、Minor 5（CR-05/06/07/08/09）、Advisory 1（CR-10）；Gate A 预检 Blocker 1（AC-01）。
- 结论：**`CHANGES_REQUIRED`（不通过）**。
- 下一动作：
  1. 编码方提交 `docs/review/records/R1-code-response.md`，逐条响应 CR-01–CR-10；
  2. 先修独立缺陷 `CR-01`/`CR-02`/`CR-03`/`CR-04`；`CR-05`/`CR-06` 等 `DR-01` 设计裁定后再定；
  3. 补测试与证据，重新冻结基线，进入 `R2`；
  4. Gate A 在代码门通过后再正式启动；`AC-01` 的证据可提前准备。
- 若 R3 仍不通过：按 `R-06`/`R-07` 输出 `DIVERGENCE-code-<YYYYMMDD>.md`，状态 `AWAITING_HUMAN`。

## 8. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| R1 | 2026-11-23 | `R1-baseline.md`（28 文件哈希） | 不通过 | 0 / 4（Gate C） | 编码方响应 + 修复，进入 R2 |
