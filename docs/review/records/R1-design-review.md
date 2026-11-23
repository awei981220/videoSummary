# R1 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md`（MVP v0.1，状态“已确认”） |
| 基线 | `sha256:2dbf827498d3370269b671f8babc51c1360da15eeb6c70401bbd326ef8a67e2d` |
| 轮次 | R1 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、4 个 Minor |

## 1. 评审范围与方法

- 覆盖 `D-01`–`D-17` 全部条目（索引见 `docs/review/REQUIREMENTS.md`）。
- 方法：逐节交叉核对（定位/决策/非目标/架构/任务模型/算法/结构/里程碑/风险）；对每处可能的歧义，检查它是否会导致两种以上实现、是否会让验收不可判定；必要时引用实现代码作为“歧义已产生实际分歧”的证据。
- 本轮**不评价代码正确性**（见 `R1-code-review.md`）；引用代码只为证明设计歧义有实际后果。

## 2. 逐条判定

| D-ID | 结论 | 依据（位置 + 原句） | 说明 |
|---|---|---|---|
| D-01 | 符合 | `docs/DESIGN.md:6-9` | 定位、输入输出、本地转写、仅摘要出网都明确。 |
| D-02 | 符合 | `docs/DESIGN.md:15` | CLI + 本地 Web，同一内核，两个平级前端。 |
| D-03 | 符合 | `docs/DESIGN.md:16` | OpenAI 兼容、三配置项、默认留空。 |
| D-04 | 符合 | `docs/DESIGN.md:17` | 仅 FunASR 本地、接口抽象保留。 |
| D-05 | 符合 | `docs/DESIGN.md:18` | 600s + 5s、合并丢边缘。 |
| D-06 | 符合 | `docs/DESIGN.md:19` | 名称与路径明确。 |
| D-07 | 符合 | `docs/DESIGN.md:21-23` | 非目标清单明确，可执行。 |
| D-08 | **歧义** | `docs/DESIGN.md:39-41` | “四个 Protocol 接口 Ingest / Audio / ASR / Summarizer”与 §5 的 `segment/base.py`、`audio/ffmpeg.py` 对不上（DR-01）。 |
| D-09 | **歧义** | `docs/DESIGN.md:44-58` | `jobs/<job_id>/` 与 CLI `-o` 的关系未定义；续跑状态/参数契约缺失（DR-02、DR-04）。 |
| D-10 | 符合 | `docs/DESIGN.md:60-72` | 名义区间/窗口/信任区/合并规则/代价都明确，可单测。 |
| D-11 | 部分 | `docs/DESIGN.md:74-76` | map-reduce 思路明确；“六段式”未给字段（DR-08）。 |
| D-12 | **部分** | `docs/DESIGN.md:78-99` | 结构树与 D-08 的接口清单冲突（DR-01）。 |
| D-13 | **歧义** | `docs/DESIGN.md:105` | “pipeline 四阶段”与架构标注的“含 summarize 的 M1”冲突；验收标准不可复现（DR-03、DR-05）。 |
| D-14 | 部分 | `docs/DESIGN.md:106` | 目标明确；“六段式”未定义（DR-08）。 |
| D-15 | 符合 | `docs/DESIGN.md:107` | typer + 配置 + 自检自愈 + `v2s run` 一条命令。 |
| D-16 | 符合 | `docs/DESIGN.md:108` | FastAPI + SSE + 无构建页 + 浏览器验收。 |
| D-17 | 部分 | `docs/DESIGN.md:110-114` | 风险已识别；venv/bin 与 bootstrap 契约未定义（DR-07）。 |

> “歧义”不是“不符合”：原文允许两种以上解释，且没有给出选择规则。评审方不替设计方选，只指出必须由设计方/人工敲定的点。

## 3. 发现（Findings）

### DR-01 [Major] “四个 Protocol 接口”与实际接口集不一致，Segmenter 契约不完整

- **依据**：`D-08`（`docs/DESIGN.md:39-41` 原句“四个 Protocol 接口 Ingest / Audio / ASR / Summarizer”）；`D-08`（`docs/DESIGN.md:72` 原句“Segmenter 接口保留”）；`D-12`（`docs/DESIGN.md:90-96` 结构树列出 `segment/base.py` 与 `audio/ffmpeg.py`）。
- **观察**：
  - 架构图只列 Ingest / Audio / ASR / Summarizer 四个接口（`docs/DESIGN.md:39-41`），但 §4.2 又说保留 `Segmenter` 接口（`docs/DESIGN.md:72`），§5 结构树也确实有 `segment/base.py`（`docs/DESIGN.md:93`）。
  - 结构树中 `audio/ffmpeg.py` 是具体实现文件，没有对应的 `audio/base.py` / Protocol（`docs/DESIGN.md:92`）；而 `segment/base.py` 有 Protocol，却未被“四个接口”列入。
  - 实现侧已出现分歧：`src/videosummary/segment/base.py:11-20` 定义了 `Segmenter` Protocol（只有 `plan`/`materialize`），`src/videosummary/pipeline.py:84` 却调用 `segmenter.merge(...)`；`src/videosummary/audio/ffmpeg.py` 只有函数、没有 Protocol。
- **影响**：接口清单无法枚举、无法验收；“接口抽象照留”没有可检查的对象；替换 Segmenter/ASR 时 `merge`/`signature` 不在契约内，扩展会破坏 Pipeline。
- **请求动作**：在设计文档中给出唯一的接口清单。二选一或明确组合：① 改为五个接口 Ingest / Audio / Segmenter / ASR / Summarizer；或 ② 明确 Audio 不需要 Protocol、Segmenter 是第五个接口。无论选哪种，把 `merge`（以及 `signature`，如属于接口）写进 Segmenter 契约，并同步 §5 结构树。
- **状态**：`OPEN`

### DR-02 [Major] 断点续跑的状态集合与参数契约缺失，且与“非终态”表述冲突

- **依据**：`D-09`（`docs/DESIGN.md:48-56`）；`D-13`（`docs/DESIGN.md:105` M1 含“断点续跑”）。
- **观察**：
  - 原文状态机把 `done`/`failed` 列为终态，并写“非终态任务可从最后完成的阶段恢复”（`docs/DESIGN.md:48-50, 56`）。
  - 但 CLI 把 `resume` 描述为“断点续跑 / LLM 配好后补摘要”（`src/videosummary/cli.py:5`，`README.md:9`）。“补摘要”对应的是 `done` 任务（终端态），与“非终态才恢复”直接冲突。
  - 原文没有定义：`failed` 任务能否续跑；`done` 但缺 `summary.md` 的任务算什么状态；`language`/`hotwords`/`chunk_seconds`/`overlap_seconds`/`summarize` 是否持久化、`resume` 如何复用；阶段产物（`audio.wav`、`chunks/`、`asr/`）在参数变化时如何失效。
- **影响**：M1 的“断点续跑”验收没有可判定对象；实现只能各自解释，已导致 `CR-01`/`CR-02`/`CR-07`。这不是代码能自行决定的问题，必须先由设计定义。
- **请求动作**：在 §4.1 增加“续跑契约”小节，至少写明：
  1. 可续跑的状态集合（`queued`…`summarizing` 的非终态？`failed`？`done` 缺摘要？）；
  2. 运行参数的持久化字段与 `resume` 的默认/覆盖规则；
  3. 阶段产物的复用条件与失效条件（参数变化、时长变化、后端变化）；
  4. “从最后完成的阶段恢复”的精确含义（跳过已完成阶段，还是幂等重跑）。
- **状态**：`OPEN`

### DR-03 [Major] M1 范围与“四阶段”表述矛盾，摘要阶段边界不清

- **依据**：`D-08`（`docs/DESIGN.md:32-41`）；`D-13`（`docs/DESIGN.md:105`）；`D-14`（`docs/DESIGN.md:106`）。
- **观察**：
  - 架构图把 “Pipeline 内核：ingest → normalize → segment(重叠) → transcribe → summarize” 整体标注为 M1（`docs/DESIGN.md:36-37`）。
  - §6 的 M1 写 “pipeline 四阶段 + 重叠分块 + FunASR + 断点续跑”（`docs/DESIGN.md:105`），M2 才是 “OpenAI 兼容 summarizer + map-reduce + 模板”（`docs/DESIGN.md:106`）。
  - “四阶段”没有列出是哪四个；按五阶段流水线，四阶段只能理解为“不含 summarize”，这与架构图的 M1 标注冲突。
  - 原文只规定“LLM 未配置时跳过摘要并明确提示”（`docs/DESIGN.md:76`），没有规定 **M1 配置了 LLM** 时怎么办。实现把它做成 `NotImplementedError`，任务直接 `FAILED`（`src/videosummary/summarize/openai_compat.py:28-29`、`src/videosummary/pipeline.py:101-105`）。
- **影响**：M1 验收边界不确定；用户按 README 配好 LLM 后跑 M1 会得到失败任务；M2 的进入条件也不清楚。
- **请求动作**：明确 M1 是否包含 `summarize`；把“四阶段”改成具体阶段名；定义 M1 在 LLM 已配置/未配置两种情况下分别应做什么（明确报错、跳过并提示、或禁用摘要），并与 README 对齐。
- **状态**：`OPEN`

### DR-04 [Major] 任务根目录 `jobs/<job_id>/` 与 CLI `-o` 输出目录的契约不一致

- **依据**：`D-09`（`docs/DESIGN.md:46-54` 原句“jobs/<job_id>/ … 服务重启后扫描 jobs 目录”）；`D-02`（`docs/DESIGN.md:15` CLI/Web 同一内核）；`D-15`（`docs/DESIGN.md:107` `v2s run` 一条命令）。
- **观察**：
  - 设计固定任务根为 `jobs/<job_id>/`，`job.json` 在其中（`docs/DESIGN.md:46-54`），并依赖“扫描 jobs 目录”恢复任务（`docs/DESIGN.md:56`）。
  - CLI 却要求用户传任意 `-o/--output`，实现直接把该目录当任务根（`src/videosummary/cli.py:37`、`src/videosummary/pipeline.py:48-51`），`job.id` 取目录名（`src/videosummary/storage/jobs.py:30`）。
  - 原文没有定义：`-o` 指向 jobs 根还是单个 job 目录；`job_id` 如何分配；CLI 任务与服务任务是否共用同一个 jobs 根；扫描时如何区分不同用户/任务的目录。
- **影响**：CLI 与 M4 服务会产生两套目录布局，“重启扫描 jobs 目录”无法统一实现；`resume`/`run` 的路径语义也不稳定。
- **请求动作**：统一任务根契约，明确 `-o` 的语义、`job_id` 生成规则、CLI 与 service 的映射关系；同步 §5 的 `storage/` 职责。
- **状态**：`OPEN`

### DR-05 [Minor] 里程碑验收标准不可复现

- **依据**：`D-13`–`D-16`（`docs/DESIGN.md:105-108`）。
- **观察**：
  - M1：“B 站测试视频重跑，600s 边界‘记录’二字完整保留”（`docs/DESIGN.md:105`）——没有测试视频 URL/本地 fixture、没有命令、没有“完整保留”的判定样例（哪一句、起止时间、期望文本）。
  - M2：“同视频产出六段式 summary.md”（`docs/DESIGN.md:106`）——没有模板字段与合格样例。
  - M3：“`v2s run` 一条命令端到端”（`docs/DESIGN.md:107`）——没有环境前置与失败判定。
  - M4：“浏览器提交任务、看进度、读结果”（`docs/DESIGN.md:108`）——没有验收步骤/截图要求。
- **影响**：验收只能凭主观；评审方无法判断“通过”是否成立，容易在最后一轮扯皮。
- **请求动作**：每个里程碑给出“输入 → 命令 → 期望 → 实际 → 判定”的验收单；M1 至少固定测试视频 URL 或 fixture、命令、`transcript.txt` 590–610s 的期望片段。
- **状态**：`OPEN`

### DR-06 [Minor] “句级时间戳”的精度与格式未定义

- **依据**：`D-01`（`docs/DESIGN.md:8` 原句“带句级时间戳的逐字稿”）；`D-13`（`docs/DESIGN.md:105` 边界验证）。
- **观察**：原文没有定义时间戳单位（秒/毫秒）、是否包含结束时间、`transcript.txt` 与 `transcript.json` 的字段格式、取整规则。实现选择 `[HH:MM:SS]` 并截断到秒（`src/videosummary/transcript.py:11-19`）。
- **影响**：无法判断“句级时间戳”是否合规；600s 边界验证依赖句边界，秒级截断可能让“记录”二字的定位产生歧义。
- **请求动作**：定义时间戳精度、字段与格式；若接受秒级，明确取整规则（截断/四舍五入）并在验收单中写死。
- **状态**：`OPEN`

### DR-07 [Minor] 环境/依赖产品化路径缺口（venv vs bin，FunASR 非 pip 依赖）

- **依据**：`D-15`（`docs/DESIGN.md:107` M3 环境自检自愈）；`D-17`（`docs/DESIGN.md:112` 原句“独立缓存 venv + 首次运行引导安装……当前复用 `~/.cache/video-to-summary/venv`，M3 产品化为自带 bootstrap”）；`D-04`（`docs/DESIGN.md:17`）。
- **观察**：
  - 风险条说复用 `~/.cache/video-to-summary/venv`，M3 产品化 bootstrap（`docs/DESIGN.md:112`）。
  - 实现侧配置目录是 `~/.videosummary`（`src/videosummary/config.py:13-15`），依赖定位搜 `~/.cache/videosummary/bin` 与旧 `bin`（`src/videosummary/deps.py:13-16`）；没有 venv 选择/创建/引导逻辑，只有 ImportError 文案（`src/videosummary/asr/funasr_local.py:48-53`）。
  - `pyproject.toml:12-16` 不包含 `funasr`/`torch`，符合“不走 pip 硬依赖”，但没有定义首次运行如何安装。
- **影响**：M3 的“环境自检自愈”没有可验收契约；新机按 README 安装后无法转写。
- **请求动作**：定义 M3 的环境契约：检测顺序（venv/PATH/缓存 bin）、安装/修复动作、失败提示、与 `~/.videosummary` 配置目录的关系；与 `D-17` 的 venv 说法对齐。
- **状态**：`OPEN`

### DR-08 [Minor] “六段式”摘要与切片粒度未定义

- **依据**：`D-11`（`docs/DESIGN.md:76` 原句“~3000 字/片……合并成六段式结构化摘要”）；`D-14`（`docs/DESIGN.md:106` 原句“同视频产出六段式 summary.md”）。
- **观察**：原文只写“六段式”，没有给出六个段落的名称、顺序、每段必填字段、空值处理；`~3000 字/片` 未说明是汉字数、字符数还是 token 数，也未说明切片是否保留时间戳。
- **影响**：M2 的模板、验收样例和“合格”判定都无法确定；不同实现会产出结构不同的摘要。
- **请求动作**：在 §4.3 给出六段式字段清单与示例；明确切片单位与时间戳保留规则；把模板路径 `prompts/` 的契约写清（变量、渲染时机）。
- **状态**：`OPEN`

## 4. 通过项（供设计方保留）

- `D-01`–`D-07` 的定位与已确认决策清晰，未发现内部矛盾。
- `D-10` 的重叠算法定义完整（名义区间、窗口、信任区、合并规则、代价），可直接单测。
- `D-11` 的 map-reduce 方向明确，符合长文摘要风险（`D-17`）的处理思路。
- `D-15`/`D-16` 的里程碑目标明确，问题主要在验收标准颗粒度（DR-05）。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 4（DR-01/02/03/04），Minor 4（DR-05/06/07/08），Advisory 0。
- 结论：**`CHANGES_REQUIRED`（不通过）**。
- 下一动作：
  1. 设计方提交 `docs/review/records/R1-design-response.md`，逐条响应 DR-01–DR-08；
  2. 修订 `docs/DESIGN.md`（建议版本 1.1，附变更说明与影响分析，遵守 `R-13`）；
  3. 冻结新基线，进入 `R2`（仍为 3 轮内的第 2 轮）。
- 关联代码门：在 DR-01/02/03/04 关闭前，`R1-code-review.md` 中依赖这些契约的 `CR-05`/`CR-06` 及 `D-08`/`D-09` 的判定保持挂起；`CR-01`/`CR-02`/`CR-03`/`CR-04` 是独立缺陷，可先行修复。
- 若 R3 仍不通过：按 `R-06`/`R-07` 输出 `DIVERGENCE-design-<YYYYMMDD>.md`，状态 `AWAITING_HUMAN`，不再自动进入第 4 轮。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| R1 | 2026-11-23 | `docs/DESIGN.md` `2dbf8274…` | 不通过 | 0 / 4 | 设计方响应 + 修订，进入 R2 |
