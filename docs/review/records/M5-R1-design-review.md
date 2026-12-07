# M5 R1 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.13 的 M5 增量（可观测性与鲁棒性） |
| 基线 | `sha256:d3715e0f522e478169fac3e20ded71fdefd0c9bc8d8485f4d2cff6239e6204c6`（工作区未提交） |
| 轮次 | **M5-R1 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、3 个 Minor |

## 1. 逐条判定

| 条目 | 结论 | 依据 | 说明 |
|---|---|---|---|
| M5 事件落盘 | 部分 | `docs/DESIGN.md:262-267` | `events.log` 方向正确；schema/run 边界/并发/失败路径未闭合（DR-M5-02/07）。 |
| LLM 调用级事件 | **不符合** | `:347`、`:562-563` | 字段与 events.log schema 脱节；reduce 未覆盖；验收无法用现有 `chat_fn` 注入（DR-M5-01/02/03）。 |
| 失败 run.json | 部分 | `:269` | 失败也写、原子写方向正确；error 脱敏/失败片定位需与事件日志统一（DR-M5-04）。 |
| 超时/Retry-After | 部分 | `:334`、`:343` | 默认 120s、Retry-After 方向正确；HTTP-date/睡眠注入未定义（DR-M5-05）。 |
| 续跑契约 | 符合 | `:265-266`、`:273` | events.log 旁路、不参与产物校验，未改 M1–M4 续跑语义。 |
| 非目标 | 符合 | `§3` | 未引入多用户/多并发/GPU 等。 |
| M5 验收单 | **部分不可执行** | `:554-574` | A2/A3 与现有注入缝不匹配；A5 写失败钩子未定义；B 依赖的事件结构不足。 |

## 2. 发现

### DR-M5-01 [Major] A2/A3 的重试与 429 验收无法通过现有 `chat_fn` 注入缝实现

- **依据**：M5 验收 A2 `docs/DESIGN.md:562` 原句“注入 `chat_fn` 使某片前 2 次失败第 3 次成功 → events.log 含该片 attempt 1/2/3”；A3 `:563` 原句“fake 响应 `429 + Retry-After: 2` → 注入的 sleep 记录实际等待 ≥2s”。现有实现 `src/videosummary/summarize/openai_compat.py:125` 原句 `self._chat = chat_fn or self._http_chat`；重试循环在 `_http_chat`（`:257-293`），`chat_fn` 是 `prompt -> str`，没有 HTTP 响应/状态码/`Retry-After`/`sleep` 注入。
- **观察**：`chat_fn` 被 `_map` 直接调用一次；若它抛错，不会进入 `_http_chat` 的重试循环；429 更不能由返回 `str` 的 `chat_fn` 表达。A2/A3 按字面无法实现，除非 fake 自己在内部模拟重试（那就没有验证生产重试路径）。
- **影响**：M5 最核心的“每次重试一条事件 + 429 退避”验收不可执行；实现者可能写出绕过生产重试逻辑的测试。
- **请求动作**：明确注入层级——`transport`/`http_client`（返回 status/headers/body）+ `sleep_fn`/clock，或把重试循环抽成可注入 `request_fn` 的纯函数；A2/A3 必须走生产重试路径；`chat_fn` 只保留为无重试的纯逻辑缝。
- **状态**：`OPEN`

### DR-M5-02 [Major] `events.log` 的 `{"ts","stage","detail"}` schema 无法支撑“哪次 run、哪片、几次、多久”的可观测目标

- **依据**：`docs/DESIGN.md:262` 原句“每行一个 JSON 对象 `{"ts", "stage", "detail"}`”；`:347` LLM 事件原句“`{slice_index, slice_count, attempt, result: ok|retry|giveup, elapsed_s, error_kind?}`……经 pipeline 的 `on_event`（stage=summarizing，detail 为单行文本）转发”；`:265` 原句“跨 `run`/`resume` 累积”；B `:573` 要求“三次运行的 events.log 连续累积成完整时间线……回答卡在哪片、重试几次、每次多久”。
- **观察**：LLM 结构化字段被压成 `detail` 字符串，events.log 顶层没有 `event_type`/`run_id`/`slice_index`/`attempt` 等字段；`run` 与 `resume` 的边界也没有 run_id。解析方只能对 `detail` 做非契约的文本猜测，无法稳定回答 B 的问题；跨 run 累积后也无法区分事件属于哪次运行。
- **影响**：M5 的“无需人工反推”目标不成立；B 的机器/人工核对不可复现；后续日志分析会被 detail 文案变化破坏。
- **请求动作**：定义版本化 JSONL schema（建议 `{ts, run_id, event_type, stage, detail?, slice_index?, slice_count?, attempt?, result?, elapsed_s?, error_kind?}`）；每次 run/resume 生成 `run_id`；LLM 字段为顶层结构化字段，`detail` 仅人类可读；更新 A1/A2/B。
- **状态**：`OPEN`

### DR-M5-03 [Major] LLM 调用级事件只按“片”建模，未覆盖 reduce 调用

- **依据**：`docs/DESIGN.md:347` 原句“每次 LLM 请求结束发一条事件……`{slice_index, slice_count, attempt, ...}`”；`:353` 原句“reduce 不缓存（输入齐了才算，成本为单次调用）”；`:345` 只规定失败片定位；B `:572` 的 timeout 可能发生在 map 或 reduce。
- **观察**：reduce 也是一次 LLM 请求，但没有 `slice_index`；schema 未定义 `kind=map|reduce` 或 reduce 的 `slice_index=null`，也没有 reduce 失败的事件/error 定位。真实验收若在 reduce 超时，事件日志无法回答“卡在哪一步”。
- **影响**：可观测性只覆盖 map；reduce 超时/429 仍会退化为“只有 error 字符串”，正是本 M5 要解决的问题。
- **请求动作**：事件增加 `kind: map|reduce`；reduce 的 slice 字段允许 null；失败 error 区分 map 片定位与 reduce 阶段；A 补 reduce timeout/429 事件用例，B 覆盖 reduce 失败。
- **状态**：`OPEN`

### DR-M5-04 [Major] 错误信息可能把响应体写进 events.log/run.json，违反“无响应体”纪律

- **依据**：`docs/DESIGN.md:347` 原句“事件只含错误类型与状态码，**不含响应体与任何请求/响应头**”；`:262` 原句“pipeline 的每个 `on_event` 调用……均落盘”；`:269` 失败 `run.json` 写 `error`；现有 `openai_compat.py:288` 的 4xx error 原句包含 `resp.text[:200]`。
- **观察**：pipeline 的失败事件/`run.json.error` 来自异常字符串；4xx 路径的异常已包含响应体截断。若 M5 按“每个 on_event 均落盘”实现，响应体可进入 events.log，违反 LLM 事件的脱敏承诺；run.json.error 也会继承。
- **影响**：可能写入服务端响应内容（含敏感/供应商信息），与 M5 的密钥/响应头纪律冲突。
- **请求动作**：在异常构造/事件落盘前统一脱敏；`error_kind`/status 与人类 detail 分离；补“4xx 响应体含 sentinel → events.log/run.json 不含 sentinel”用例。
- **状态**：`OPEN`

## 3. Minor

### DR-M5-05 [Minor] `Retry-After` 只按整数秒解析，未覆盖 HTTP-date；`elapsed_s` 是否含退避未定义

- **依据**：`docs/DESIGN.md:343` 原句“尊重响应 `Retry-After` 头（秒数，封顶 60s）”；`:347` `elapsed_s` 未定义是单次请求耗时还是含等待。
- **影响**：符合 RFC 的 HTTP-date 形式会退化为指数退避；B 的“每次多久”可能把等待算进/不算进，时间线无法解释。
- **请求动作**：明确支持秒数与 HTTP-date；`elapsed_s` 定义为单次请求耗时（另可加 `wait_s`）；补解析边界用例。
- **状态**：`OPEN`（Minor）

### DR-M5-06 [Minor] A5 日志写失败、A3 sleep 注入缺少设计级 seam

- **依据**：`docs/DESIGN.md:565` 原句“使 events.log 不可写（注入写失败钩子）”；`:563` 原句“注入的 sleep 记录”；设计未定义 writer/sleep 的参数名或注入点。
- **影响**：验收 A3/A5 的“注入”没有契约，测试可能 monkeypatch 或绕过生产包装器。
- **请求动作**：定义 `event_writer`/`sleep_fn` 注入缝（构造参数或 pipeline 参数），与 M1–M4 的注入纪律一致；A3/A5 走该缝。
- **状态**：`OPEN`（Minor）

### DR-M5-07 [Minor] append-only JSONL 的崩溃半行/解析容错未定义

- **依据**：`docs/DESIGN.md:262` 原句“JSONL 追加写”；`:264` 只规定写失败吞掉，没有“崩溃留下半行”时读取方如何处理。
- **影响**：events.log 末行可能不是合法 JSON；B/后续工具直接逐行解析会失败，反而增加人工排查。
- **请求动作**：规定读取方跳过最后一条不可解析行（或写入时单行原子追加）；补半行容错用例。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- `events.log` 旁路、append-only、不参与续跑、写入失败不影响主流程，方向正确。
- `run.json` 失败也写、原子写、`status/failed_stage/error`，补上了真实故障的空白。
- `timeout_seconds` 默认 120s、429 尊重 `Retry-After`，针对真实 read timeout 故障合理。
- `event_hook` 与 M1–M4 注入纪律一致；不新增 SSE 事件类型、不改 M1–M4 续跑/缓存键。
- M5 验收 B 的“正常→超时失败→恢复补片”三步接近真实故障路径。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 4（DR-M5-01/02/03/04），Minor 3（DR-M5-05/06/07）。
- 结论：**M5-R1 不通过**。设计方需修订 v1.14，重点闭合：重试/429 注入缝、events.log 版本化结构化 schema + run_id、reduce 事件、错误脱敏。
- 下一动作：
  1. 设计方提交 `M5-R1-design-response.md`；
  2. 修订 v1.14；
  3. 冻结新基线，进入 **M5-R2**。
- 若 M5-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不自动进入第 4 轮。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-R1 | 2026-12-07 | v1.13 `d3715e…`（未提交） | 不通过 | 4 | 修订 v1.14，进入 M5-R2 |
