# M4 R2 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.12 的 M4 增量（DR-M4-01~07 修订） |
| 基线 | `sha256:832e456ecac9ac979909c5771cde1a59bb2bf1766dcb2c7e77ebce10603d0c9b` |
| 轮次 | **M4-R2 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 2 个 Minor 条件） |
| 结论 | **通过**：R1 的 4 Major/3 Minor 已闭合；M4 设计定稿，2 个边界 Minor 进 Gate C 验证 |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（v1.12） | 说明 |
|---|---|---|---|
| DR-M4-01 非回环 host + 无认证 | `CLOSED` | `docs/DESIGN.md:354` | `--host` 仅接受 `127.0.0.1`/`localhost`/`::1`；非回环拒绝启动（exit 1 + 原因）；B 仅回环。 |
| DR-M4-02 EventSource 终态重连循环 | `CLOSED` | `:373`、`:379` | 静态页收到 `done`/`failed` 必须 `eventSource.close()`；B 期望“终态后无持续重连”。 |
| DR-M4-03 done 缺摘要 resume | `CLOSED` | `:366`、`:245` | 新增 `done + summarize=true + summary 缺/失效` → 仅跑 summarize；与 CLI 补摘要契约同语义。 |
| DR-M4-04 snapshot/订阅竞态 | `CLOSED` | `:373` | per-job 锁内“先注册订阅、再读快照”；允许重复、不允许丢；A 补竞态用例。 |
| DR-M4-05 Web source 类型 | `CLOSED` | `:364` | Web 面只接受 http/https URL；非 URL 400；本地文件走 CLI。 |
| DR-M4-06 job_id 校验/路径包含 | `CLOSED` | `:371` | 正则 `^\d{8}-\d{6}-[a-z0-9]{4}$` + `resolve()` 必须在 jobs 根内；非法 404。 |
| DR-M4-07 静态页 XSS | `CLOSED` | `:379` | 不可信文本只用 `textContent`；摘要 `<pre>` 纯文本；禁止 `innerHTML` 拼接。 |

## 2. 新发现（Minor 条件）

### DR-M4-08 [Minor] 连接已终态任务时，是否发送终态事件未定义，可能仍触发 EventSource 重连

- **依据**：`docs/DESIGN.md:373` 原句“连接即回放当前状态快照……任务到达终态后服务端发送 `done`/`failed` 并关闭流”；`:379` 静态页“收到 `done`/`failed` 后调用 `eventSource.close()`”。
- **观察**：如果客户端连接的已经是 `done`/`failed` 任务，服务端可能只回放 `snapshot`（stage 已终态）然后关闭，而不发送 `done`/`failed` 事件；页面按契约只在收到 `done`/`failed` 时 `close()`，于是仍会触发自动重连。设计没有写“已终态连接也补发一次终态事件，或页面在 snapshot.stage 为终态时也 close”。
- **影响**：查看已完成任务时仍可能出现“重连→回放→关闭”循环；A 第 3 条只覆盖运行中任务。
- **请求动作**：明确二选一——服务端对已终态连接在 snapshot 后补发一次 `done`/`failed`；或静态页在 `snapshot.stage` 为终态时也 `eventSource.close()`。A 补“连接已完成任务”用例。
- **状态**：`OPEN`（Minor）

### DR-M4-09 [Minor] `done + 缺 summary + LLM 未配置` 的 Web resume 反馈未定义

- **依据**：`docs/DESIGN.md:366` 原句 `done + summarize=true + summary 缺失/失效 → 重新入队仅跑 summarize`；`:311` 原句“`resume` 补摘要时提示‘未配置 LLM，无法补摘要’并保持 `done`，不视为错误”。
- **观察**：Web 端点会接受并入队，但 `run_pipeline` 在 LLM 未配置时会跳过摘要、任务仍 `done`；API/SSE/UI 没有“无法补摘要”的明确反馈，用户可能误以为重试成功。
- **影响**：Web 补摘要路径在未配置 LLM 时行为模糊；验收 A-5 的 done 缺摘要用例默认已配置 LLM。
- **请求动作**：定义 Web resume 在 LLM 未配置时返回 409/400（含可读 detail），或入队后以 SSE/任务 error 明示“未配置 LLM，无法补摘要”；补 A 用例。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- host 仅回环、Web source URL-only、`{id}` 正则 + 路径包含、XSS textContent，均收窄暴露面且不引入认证/多用户，符合 §3 Non-goals。
- resume 已覆盖 `done + 缺/失效 summary`，与 M2/CLI 契约一致。
- SSE per-job 锁内“先订阅后快照”以最小复杂度消除丢事件窗口；允许重复、客户端幂等，符合单 Worker/状态快照模型。
- 终态 `eventSource.close()` 写入静态页契约。
- §6.4 A 已补非回环/非 URL/非法 id/竞态/close 断言；B 注明仅回环、终态无重复连接。
- M1–M3 契约未被改变。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 2（DR-M4-08/09）。
- 结论：**M4-R2 通过（带 2 个 Minor 条件）**。M4 设计定稿 v1.12，设计门关闭。
- 下一动作：进入 **M4 Gate C**；编码/测试必须落实：
  1. 已终态连接补发终态事件或页面按 snapshot.stage close；
  2. done 缺摘要 + LLM 未配置的明确反馈；
  3. 其余 M4 A 断言与 M1–M3 65 用例回归。
- 两个 Minor 不重开设计轮次；Gate C 验证。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-R1 | 2026-11-24 | v1.11 `3d2df7…` | 不通过 | 4 | 修订 v1.12 |
| M4-R2 | 2026-11-24 | v1.12 `832e45…` | **通过（2 Minor）** | 0 | M4 Gate C |
