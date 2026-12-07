# M5 R3 设计/需求评审报告（Gate D · 终评）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.15 的 M5 增量（DR-M5-08~10 修订） |
| 基线 | `sha256:ed0e5f669d80d3cfb1f161948584cd6933b5c1ccd4f9280b63dcab35ec6a5f80`（工作区未提交） |
| 轮次 | **M5-R3 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（1 个 Minor 条件） |
| 结论 | **通过**：R2 的 1 Major/2 Minor 已闭合；M5 设计定稿，进入 Gate C |

## 1. R2 发现复核

| Finding | 状态 | 复核依据（v1.15） | 说明 |
|---|---|---|---|
| DR-M5-08 生产 event_hook/writer 桥接 | `CLOSED` | `docs/DESIGN.md:296`、`:387`、`:599` | EventSink 唯一出口；`event_writer(event: dict)` 结构化；默认 summarizer 自动注入 event_hook；`llm_transport`/`llm_sleep_fn` 仅在默认路径透传；A 至少一条默认路径用例。 |
| DR-M5-09 event_hook 异常/顺序 | `CLOSED` | `:296`、`:385`、`:602` | hook/writer 一切异常调用处吞掉；EventSink 加锁；schema 增加 `seq`（run_id 内从 1 单调递增）；A5 覆盖 writer/hook 异常。 |
| DR-M5-10 失败终态事件 | `CLOSED` | `:296`、`:602` | pipeline `except` 在 set_stage(FAILED) 后经 EventSink 发 `stage=failed`，error 脱敏；A1 断言 failed 行。 |

## 2. 剩余 Minor（Gate C 条件）

### DR-M5-11 [Minor] EventSink 未显式规定为 LLM 行补 `event_type="llm"` / `stage="summarizing"`

- **依据**：`docs/DESIGN.md:288` schema 必填 `{v, ts, run_id, seq, event_type, stage}`；`:296` 原句“EventSink 补齐 `v/ts/run_id/seq` → `event_writer(event)` 落盘 → 把 `detail` 转发给 `on_event`”（只列 v/ts/run_id/seq）；`:386` LLM 事件字段原句 `{kind, slice_index, slice_count, attempt, result, elapsed_s, wait_s?, error_kind?}`（无 `event_type`/`stage`）；A1 `:602` 要求每行必填 `stage`/`event_type`，A2 `:603` 要求 LLM 行。
- **观察**：若 EventSink 只补 `v/ts/run_id/seq`，由 `event_hook` 送来的 LLM 事件没有 `event_type`/`stage`，events.log 的 LLM 行会缺必填字段；A1/A2 可能失败，或实现者自行约定一个不在设计里的字段。
- **影响**：M5 schema 的必填字段与事件桥接不完全闭合；验收可能出现“LLM 行字段不全”。
- **请求动作**：在 EventSink 契约中写死：`event_hook` 事件一律置 `event_type="llm"`、`stage="summarizing"`（或要求 hook 自带并由 EventSink 校验）；A1/A2 断言。设计门不因此重开，Gate C 验证。
- **状态**：`OPEN`（Minor，Gate C 条件）

## 3. 过程 Advisory（不阻断）

**AD-M5-R3-01**：v1.15 仍在工作区未提交。设计已通过，但进入 Gate C 前应由设计方提交 v1.15；否则代码实现引用的基线仍是非版本化工作区。该条为流程留项，不是设计缺陷。

## 4. 通过项

- EventSink 唯一出口、结构化 `event_writer(event)`、默认 summarizer 自动 hook、`llm_transport/llm_sleep_fn` 生产路径，已闭合 DR-M5-08。
- `seq`/`run_id`/锁/异常吞掉，已闭合并发可观测性与旁路纪律。
- `failed` 终态事件路径写死；A1 覆盖失败行。
- LLM map/reduce、错误脱敏、Retry-After HTTP-date、半行容错、A2/A3/A4/A5/A6/A7 均保留。
- M1–M4 契约不变；events.log 旁路、不参与续跑。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 1（DR-M5-11）。
- 结论：**M5-R3 通过（带 1 个 Minor 条件）**。M5 设计定稿 v1.15，设计门关闭。
- 下一动作：
  1. 设计方提交 v1.15（AD-M5-R3-01）；
  2. 进入 **M5 Gate C**：实现 EventSink/默认 hook/seq/failed 行/transport/Retry-After/脱敏；
  3. Gate C 核对 DR-M5-11（LLM 行 event_type/stage）与 §6.5A/B。
- 不再开第 4 轮设计；若 Gate C 实现无法满足 DR-M5-11，退回编码方补实现，不重开设计门。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-R1 | 2026-12-07 | v1.13 `d3715e…` | 不通过 | 4 | 修订 v1.14 |
| M5-R2 | 2026-12-07 | v1.14 `4341a8…` | 不通过 | 1 | 修订 v1.15 |
| M5-R3 | 2026-12-07 | v1.15 `ed0e5f…` | **通过（1 Minor）** | 0 | M5 Gate C |
