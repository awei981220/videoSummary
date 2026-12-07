# M5 R2 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.14 的 M5 增量（DR-M5-01~07 修订） |
| 基线 | `sha256:4341a892de591d5d7ebabacca73c97899f6ac3c8f6c1f26f6623f1ad8153c175`（工作区未提交） |
| 轮次 | **M5-R2 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：R1 的 4 Major/3 Minor 已闭合；但生产路径缺少 event_hook/event_writer 的结构化事件桥接（1 Major + 2 Minor） |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（v1.14） | 说明 |
|---|---|---|---|
| DR-M5-01 重试/429 注入 | `CLOSED` | `docs/DESIGN.md:374` | 新增 `transport` + `sleep_fn`，重试循环留生产代码；`chat_fn` 明确无重试纯逻辑缝；A2/A3 走 fake transport。 |
| DR-M5-02 events.log schema/run_id | `CLOSED` | `:277-285` | 版本化 schema `v/ts/run_id/event_type/stage`，LLM 字段顶层，run_id 区分执行边界。 |
| DR-M5-03 reduce 事件 | `CLOSED` | `:375` | `kind=map|reduce`；reduce slice 字段 null；失败定位区分。 |
| DR-M5-04 错误脱敏 | `CLOSED` | `:369` | 持久化产物只含状态码+错误类型+定位，移除 4xx `resp.text` 截断；A4 补哨兵。 |
| DR-M5-05 Retry-After/elapsed | `CLOSED` | `:367`、`:375` | 秒数 + HTTP-date；`elapsed_s` 不含退避，`wait_s` 单列。 |
| DR-M5-06 event_writer/sleep seam | `CLOSED` | `:285`、`:374` | `run_pipeline(..., event_writer=None)`；sleep_fn。 |
| DR-M5-07 半行容错 | `CLOSED` | `:285-290` | 读取方跳过不可解析行；A6。 |

## 2. 新发现

### DR-M5-08 [Major] 生产路径没有把 `event_hook`/结构化事件接到 `event_writer`，B 真实运行不会产生 LLM 事件

- **依据**：
  - `docs/DESIGN.md:374` 定义 `OpenAICompatSummarizer(..., event_hook=None, transport=None, sleep_fn=None)`；
  - `:376` 原句“事件经 pipeline 的 `on_event`（stage=summarizing，detail 为单行文本，结构化字段走 §4.1 schema 顶层）转发并落盘”；
  - `:285` 只定义 `run_pipeline(..., event_writer=None)`；
  - `:588` 验收 A 的写法是 `run_pipeline(..., summarizer=OpenAICompatSummarizer(..., event_hook=...), event_writer=...)`，即 **显式注入自定义 summarizer**；
  - 现有生产路径 `src/videosummary/pipeline.py:349` 原句 `summarizer = OpenAICompatSummarizer(cfg.llm, language=language)`，没有传 `event_hook`。
- **观察**：默认 `summarizer` 的 LLM 事件回调为 `None`；B 的 `v2s resume` 走默认路径，因此不会产生任何 `event_type="llm"` 行。A 用例因显式传 `event_hook` 而通过，不能证明生产/Web/CLI 的 M5 可观测性。
  另外，`event_hook` 的签名（只收什么参数）与 `event_writer` 的签名（收字符串还是结构化 dict）没有定义；`on_event` 只有 `(stage, detail)`，无法直接承载 `event_type`/`run_id`/`kind`/`slice_index`/`attempt` 等顶层字段——设计没有说明由谁把结构化事件写入 `event_writer`。
- **影响**：M5 的核心目标（真实故障可追溯）在生产默认路径上不成立；B 的“三次执行 events.log 含 LLM 事件”会失败；A 只测了注入路径。
- **请求动作**：明确事件模型与桥接：
  1. 定义 `Event`（dict/ dataclass）：`v/ts/run_id/event_type/stage` + 可选 LLM 字段；
  2. `event_writer(event)` 接收结构化事件；`event_hook(event)` 由 summarizer 调用；
  3. `run_pipeline` 默认构造 summarizer 时注入 `event_hook`（写 event_writer + 转发 on_event detail），CLI/Web 自动获得；
  4. A 至少一条用例使用**默认 summarizer + fake transport**（而不是显式注入带 hook 的 summarizer）证明生产路径。
- **状态**：`OPEN`

## 3. Minor

### DR-M5-09 [Minor] `event_hook` 在 map 并发线程中抛异常/顺序未定义

- **依据**：`docs/DESIGN.md:374` 只写 `event_hook` 可选；`:285` 只规定 `event_writer` 写失败吞掉；map 并发（`:378`）下 hook 由多个线程调用。
- **观察**：若 event_hook 抛异常，是否影响 LLM 调用/汇总未定义；事件顺序只有 `ts`，没有序号；并发 hook 的异常可能把“旁路日志”变成主流程失败点。
- **影响**：违反“日志旁路、不影响主流程”；并发事件顺序不可判定。
- **请求动作**：明确 event_hook 的所有异常吞掉（与 writer 同纪律）、可重入/线程安全；如需顺序，加单调 `seq` 或明确按 ts 排序。
- **状态**：`OPEN`（Minor）

### DR-M5-10 [Minor] 失败终态事件由哪条路径发出未写死，A1 的 failed 行可能缺失

- **依据**：`docs/DESIGN.md:262` 原句“pipeline 的每个 `on_event` 调用（含 `failed`/`done` 终态）”；现有 `pipeline.py:379-381` 的 `except` 只 `job.set_stage(FAILED)`，没有 `on_event(FAILED)`；`run.json` 失败写入在 M5 才加。
- **观察**：设计没有指定失败路径由 pipeline `except` 补发 `on_event(FAILED)`，还是由 `run.json`/事件包装器直接写 failed 行；A1 要求 failed 终态有对应行，实现者可能漏。
- **影响**：失败任务的 events.log 可能没有终态行，B 的失败时间线不完整。
- **请求动作**：明确失败终态事件在 pipeline `except` 中统一发出（含 error 脱敏），或由事件包装器在 run.json 失败时补写；A1 断言 failed 行。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- events.log 版本化 schema、run_id、LLM 顶层字段、reduce 事件、错误脱敏、HTTP-date/Retry-After、event_writer/sleep_fn、半行容错均已写入 v1.14。
- A2/A3/A4/A5/A6 的注入层级已从 `chat_fn` 修正为 `transport`+`sleep_fn`，能走生产重试路径。
- 失败 run.json 的 status/failed_stage/error 语义明确。
- M1–M4 已验收行为保持不变；events.log 旁路、不参与续跑。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 1（DR-M5-08），Minor 2（DR-M5-09/10）。
- 结论：**M5-R2 不通过**。设计方需修订 v1.15，重点闭合生产 `event_hook`→`event_writer` 的结构化桥接与默认 summarizer 注入；同时补事件异常/终态失败路径。
- 下一动作：
  1. 设计方提交 `M5-R2-design-response.md`；
  2. 修订 v1.15，冻结基线；
  3. 进入 **M5-R3**（最后一轮）。
- 若 M5-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不自动进入第 4 轮。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-R1 | 2026-12-07 | v1.13 `d3715e…` | 不通过 | 4 | 修订 v1.14 |
| M5-R2 | 2026-12-07 | v1.14 `4341a8…` | 不通过 | 1（DR-M5-08） | 修订 v1.15，进入 M5-R3 |
