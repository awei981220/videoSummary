# M5-P1 设计/收口修订评审报告（DESIGN v1.17）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.17 的 M5 收口修订（AR-M5-01 + 两条 Gate A Advisory） |
| 基线 | `sha256:4104a4ad1216ba7d874a48a44a2ea1fa30141707bf4a0984884fa496b11a8956` |
| 轮次 | **M5-P1**（M5-A1 后的收口修订，不重开 M5 Gate D R4） |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：AR-M5-01/02 语义可接受，但 v1.17 使 M5-A1 证据失效且 timeout 线性递增无上限（2 Major + 2 Minor） |

## 1. 语义项判定

| 项 | 结论 | 依据 | 说明 |
|---|---|---|---|
| AR-M5-01 错误文本口径 | **接受** | `docs/DESIGN.md:400`；`openai_compat.py` final error；`test_persisted_error_excludes_raw_exception` | 持久化 `job.json/run.json`、stage 终态 detail 只留状态/类型/定位；底层原文只进 LLM 事件 detail；测试通过。 |
| AR-M5-02 空内容可重试 | **有条件接受** | `:398`、`:406`；`empty_content` enum；`test_empty_content_*` | `empty_content` 语义正确；但真实证据仅到 v1.16，v1.17 行为未重跑。 |
| AR-M5-03 读超时线性递增 | **需修改** | `:398`；`openai_compat.py:387` | 无总上限/总预算；`timeout_seconds × attempt` 使默认 120s 的最坏总等待达 1200s，180s 配置达 1800s；provider 卡死时反而放大故障窗口（DR-M5-P1-02）。 |

## 2. 发现

### DR-M5-P1-01 [Major] v1.17 改变了 timeout/空内容行为，但 M5-A1 证据未重跑，不能继续作为当前代码的验收依据

- **依据**：
  - `docs/DESIGN.md:33` 原句“三处均为既有行为的收敛/增补，无需求方向变化；M1–M5 已验收行为不回退”；
  - `openai_compat.py:387` 改为 `timeout=self.config.timeout_seconds * attempt`；
  - `openai_compat.py:417-438` 空内容从“一次 giveup”改为“retry ×3 + giveup”；
  - M5-A1 证据 `M5-A1-evidence.md:39` 阶段 3 的 timeout=1 实测 `elapsed 1.40/1.25/1.26`，新代码会变成 1/2/3/4；`:48` 阶段 4a 空内容一次 giveup，新代码会重试。
- **观察**：M5-A1 通过时代码是 `ba9dc6d`，v1.17 代码 `5dcff32` 已改变两条被验收的行为；当前没有 v1.17 的真实 `phase3/phase4a` 重跑证据。设计却称“M1–M5 已验收行为不回退”，与事实不符。
- **影响**：M5 收口状态不能直接沿用；用户的 timeout=1 故障复现、空内容失败/恢复链路都需再次真实验收，否则 A1 结论与当前代码脱节。
- **请求动作**：要么回退 v1.17 行为变更，要么补一次 **M5-A2**（至少重跑 phase3、phase4a/4b），并把 M5-A1 标注为“v1.16 历史验收”。不能以现有 A1 证据宣称 v1.17 已收口。
- **状态**：`OPEN`

### DR-M5-P1-02 [Major] timeout 线性递增没有总上限/总预算，放大 provider 卡死时的时间窗口

- **依据**：`docs/DESIGN.md:398` 原句“第 n 次尝试（含首次）读超时 = `timeout_seconds` × n”；`openai_compat.py:387` 实现；默认 `max_retries=3`（4 次尝试）。
- **观察**：默认 120s 下 4 次 timeout 合计 `120+240+360+480 = 1200s`（20min），用户配置 180s 时 `1800s`（30min），再加 1/2/4s 退避。没有单次上限、总预算或“放弃”阈值；一个持续卡死的 provider 会把单片刻等待放大到 20–30 分钟，比原故障更难恢复。
- **影响**：M5 的“鲁棒性”目标被反向削弱；`timeout_seconds` 从“单次请求预算”变成不可预测的累计预算；用户无法通过配置约束总时长。
- **请求动作**：定义并实现上限——如 `per_attempt = min(base*n, cap)` 且 `total_timeout_budget`，或保留 `timeout_seconds` 为单次上限、总预算单列；补“超上限即 giveup”的测试，并在 §4.3 写清“读超时/总超时”差异。
- **状态**：`OPEN`

### DR-M5-P1-03 [Minor] 设计写“读超时”，实现传的是 httpx 整体 timeout

- **依据**：`docs/DESIGN.md:398` 原句“读超时”；`openai_compat.py:387` 原句 `timeout=self.config.timeout_seconds * attempt`；`_HttpxTransport` 直接把该 float 传给 `httpx.request`。
- **观察**：httpx 的 float timeout 同时约束 connect/read/write/pool，不是纯 read timeout；`timeout_seconds` 的语义与设计文案不完全一致。
- **影响**：用户按“读超时”调参时，连接/写入阶段也被乘数放大；行为解释不清。
- **请求动作**：改用 `httpx.Timeout(read=...)` 或把文档改为“整体请求超时”；与 P1-02 的总预算一起定义。
- **状态**：`OPEN`（Minor）

### DR-M5-P1-04 [Minor] 空内容重试的真实证据仍停留在 v1.16 的 phase4a/4b

- **依据**：`M5-A1-evidence.md:48-49` 的 4a（空内容一次 giveup）/4b（重试成功）来自 v1.16 代码；v1.17 代码 `openai_compat.py:417-438` 已改为自动重试，M5-A1 没有对应的新证据。
- **观察**：自动化 `test_empty_content_retryable_exhaustion` / `test_empty_content_recovers_on_retry` 覆盖逻辑，但不能替代真实 provider 行为（4a/4b 的 114.5s/66.9s 时序）。
- **影响**：v1.17 空内容语义只有单测，没有真实调用证据；与 P1-01 的 A2 补验绑定。
- **请求动作**：M5-A2 重跑 phase4a/4b；若真实 provider 仍空内容，记录重试次数/耗时。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- AR-M5-01：持久化 error 收敛为类型/定位/次数；底层原文只进 LLM 事件 detail；`run.json`/job 不含 raw sentinel；测试通过。
- AR-M5-02：`empty_content` enum、指数退避、耗尽 giveup、恢复用例已实现。
- 101 测试通过（M1–M4 79 + M5 22），compileall 通过。
- 事件 schema/run_id/seq/EventSink/默认 hook 等 M5 基础契约未回退。

## 4. 结论与下一动作

- 阻断项：Major 2（M5-P1-01/02），Minor 2（M5-P1-03/04）。
- 结论：**v1.17 不能作为 M5 收口版本**。AR-M5-01/02 语义方向可接受，但必须：
  1. 给 timeout 递增加总上限/总预算，并澄清 read/overall 语义；
  2. 补 M5-A2 真实证据（phase3、phase4a/4b）或回退行为变更；
  3. 更新 M5-A1 状态为“v1.16 历史验收”，不再宣称当前代码已 A1。
- 本条不是新里程碑；不输出 M5 分歧摘要，但 M5 收口状态需人工确认后再改“已完成”。

## 5. 轮次记录

| 项 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-P1 | 2026-12-07 | v1.17 `4104a4…` | 不通过 | 2（P1-01/02） | v1.18 + M5-A2 |
