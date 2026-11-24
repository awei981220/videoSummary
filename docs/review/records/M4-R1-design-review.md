# M4 R1 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.11 的 M4 增量（§2、§4.1、§4.5、§4.6、§5、§6.4） |
| 基线 | `sha256:3d2df7634f39c7e0d804ce7ce41b7abf69f57499c1c69271205f7929b0d6502b` |
| 轮次 | **M4-R1 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、3 个 Minor |

## 1. 逐条判定

| 条目 | 结论 | 依据 | 说明 |
|---|---|---|---|
| D-16 FastAPI + SSE + 无构建页 | 部分 | `REQUIREMENTS.md:165-171`；`DESIGN.md:338-363` | 路由/SSE/静态页骨架完整；安全边界、SSE 终态重连、resume 补摘要、snapshot 竞态未闭合（DR-M4-01/02/03/04）。 |
| D-02 同内核 | 符合 | `DESIGN.md:342`、`:361` | `run_pipeline` 复用、`JobRunner(pipeline_fn=...)` 注入明确。 |
| D-09 任务/重启恢复 | 符合 | `DESIGN.md:359` | 非终态→failed、显式 resume、不自动重跑，符合 D-09 的“可恢复”语义。 |
| D-12 结构/打包 | 符合 | `DESIGN.md:386` | `web/` 进包、静态页 package data。 |
| §6.4 验收单 | 部分 | `DESIGN.md:482-502` | A 覆盖 API/SSE/串行/重启/失败；缺 host 边界、EventSource 客户端关闭、done 缺摘要 resume、snapshot 竞态。 |
| §3 Non-goals | 符合 | `DESIGN.md:203-205` | 未引入多用户/多并发/GPU 等。 |

## 2. 发现

### DR-M4-01 [Major] `--host` 允许非回环监听，但服务无认证

- **依据**：`docs/DESIGN.md:340` 原句“`v2s serve [--host 127.0.0.1] ...`。默认仅监听回环地址；**无认证**”；`:171` M4 决策也写“默认仅回环监听、无认证”。
- **观察**：`--host` 是任意字符串参数，用户可传 `0.0.0.0`/`::`，服务会以无认证方式暴露到局域网；没有任何“仅回环”强制或 remote 显式确认/令牌。
- **影响**：与“本地单机工具”的安全边界不一致；可被 LAN 内他人创建任务、读取逐字稿/摘要、触发 URL 下载。
- **请求动作**：三选一——① 删除 `--host`，固定回环；② 非回环必须显式 `--allow-remote` + 一次性 token/认证；③ 拒绝非 loopback host。补 A 测试（`0.0.0.0` 被拒/需确认），B 只在回环验收。
- **状态**：`OPEN`

### DR-M4-02 [Major] SSE 终态后服务端关闭流，EventSource 会自动重连，形成循环

- **依据**：`docs/DESIGN.md:357` 原句“任务到达终态后服务端关闭流（浏览器 EventSource 自动重连时重新收到 snapshot + 终态后再次关闭，**无脏循环**）”；`:363` 静态页只写使用 EventSource，未写终态 `close()`。
- **观察**：浏览器 `EventSource` 在连接被服务端关闭后会自动重连（除非客户端调用 `close()`）。服务端每次重连都回放 snapshot + 终态并再次关闭，实际会形成“重连→关闭→重连”的循环，不是“无脏循环”。
- **影响**：任务完成后页面持续发请求/重连，日志与资源浪费，UI 可能反复刷新终态。
- **请求动作**：明确静态页在收到 `done`/`failed` 后调用 `eventSource.close()`；或服务端提供客户端可识别的终态并停止自动重连策略。A 加 JS/客户端逻辑用例，B 浏览器观察终态后无重复连接。
- **状态**：`OPEN`

### DR-M4-03 [Major] `POST /api/jobs/{id}/resume` 未覆盖 `done + 缺 summary.md`（M2 补摘要契约）

- **依据**：`docs/DESIGN.md:352` 原句“非终态 / `failed` → 重新入队……`done` 且产物齐全 → 200 no-op；`queued` / 运行中 → 409”；M2 契约 `:169`、`:231` 原句“`done + params.summarize=true + 缺 summary.md` 的 `resume` 自动补摘要”。
- **观察**：Web 端点只定义“done 且产物齐全 no-op”，没有定义“done 但缺 summary.md（或 summary 无效）”。按字面，done 缺摘要既不是“产物齐全 no-op”，也不在“非终态/failed”里，行为未定义；M2 的补摘要能力在 Web 上不可达。
- **影响**：Web 任务无法补摘要；M4 与 M2 的 resume 语义不一致；UI 重试/补摘要功能缺失。
- **请求动作**：明确 `done + 缺/失效 summary` → 重新入队只跑 summarize（复用 `run_pipeline` 的 M2 补摘要路径），`done + 齐全` → 200 no-op；补 A 用例；与 CLI `resume` 对照。
- **状态**：`OPEN`

### DR-M4-04 [Major] SSE “snapshot 回放 → 订阅事件”存在竞态，可能丢事件

- **依据**：`docs/DESIGN.md:357` 原句“连接即回放当前状态快照，随后按事实推送”；未定义快照与事件订阅的原子顺序、事件序列号或 per-job backlog。
- **观察**：若任务在“读取快照”与“注册订阅”之间完成一个阶段，该 `stage`/`progress` 事件不会出现在 snapshot，也未被订阅者收到；A 第 3 条只要求 snapshot + stage 序列，无法证明无丢失。
- **影响**：浏览器可能长期停留在旧阶段，直到下一个事件/终态；SSE 进度不可靠。
- **请求动作**：明确“先订阅、后快照”或 per-job 事件序号/backlog（snapshot 带 seq，客户端按 seq 去重/补拉）；A 用可控 fake 在 snapshot 与订阅之间注入阶段变化并断言不丢。
- **状态**：`OPEN`

### DR-M4-05 [Minor] Web `POST /api/jobs` 只校验 source 非空，未限制本地路径/URL 类型

- **依据**：`docs/DESIGN.md:350` 原句只写“source 为空 → 400”；`:342` 任务目录复用 CLI 的 source 语义。
- **观察**：无认证的本地 Web 接受任意 `source` 字符串，包括任意本地文件路径；没有 allowlist/URL-only/路径根限制。与 CLI 的“本地文件”能力混用，Web 端扩大了可访问文件面。
- **影响**：本地/浏览器侧可提交任意路径读取；与 DR-M4-01 叠加时风险更大。
- **请求动作**：定义 Web source 策略（URL-only，或本地路径限定在允许根目录）；非法 source 400；补 A 用例。
- **状态**：`OPEN`（Minor）

### DR-M4-06 [Minor] `{id}` 路由未定义 job_id 校验/路径包含

- **依据**：`docs/DESIGN.md:351-355` 所有 `/api/jobs/{id}/...` 直接用 id 拼任务目录；未写 id 正则或路径包含检查。
- **观察**：若实现直接 `jobs_root / id`，`id` 含 `..`/分隔符时可能逃逸 jobs 根；至少应拒绝非 `<yyyymmdd-hhmmss>-<随机4位>` 的 id。
- **影响**：目录穿越/越权读取风险；错误 id 的 404 语义不明确。
- **请求动作**：定义 id 正则并在所有路由做路径包含校验；非法规格 400/404；补 A 用例。
- **状态**：`OPEN`（Minor）

### DR-M4-07 [Minor] 静态页“渲染逐字稿/摘要”未定义转义，存在 XSS 面

- **依据**：`docs/DESIGN.md:363` 原句“逐字稿/摘要渲染”；逐字稿/LLM 输出是不可信文本。
- **观察**：无构建静态页若用 `innerHTML` 插入 transcript/summary，视频字幕或 LLM 输出中的 HTML/JS 可执行；设计未要求 `textContent`/转义。
- **影响**：本地页面 XSS（可读取同源 API/任务数据）；与无认证服务叠加。
- **请求动作**：明确只用 `textContent`/安全 Markdown 渲染；补静态页检查（不含 `innerHTML` 拼接不可信内容）。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- REST 路由、job 模型、jobs 根/job_id 规则、单 Worker FIFO、重启恢复（非终态→failed，不自动重跑）方向正确。
- `create_app(runner=..., jobs_root=...)`、`JobRunner(pipeline_fn=...)` 注入缝与 M1–M3 测试纪律一致。
- 静态页无构建、package data、FastAPI/uvicorn 硬依赖、`v2s serve` 命令入口清晰。
- §6.4 A 覆盖创建/端到端/SSE/串行/重启/失败/静态页/密钥；B 覆盖真实浏览器 URL 任务。
- Non-goals 未被 M4 增量引入。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 4（DR-M4-01/02/03/04），Minor 3（DR-M4-05/06/07）。
- 结论：**M4-R1 不通过**。设计方需修订 v1.12，重点闭合 host 安全边界、EventSource 终态关闭、done 缺摘要 resume、snapshot 竞态；Minor 一并处理。
- 下一动作：提交 `M4-R1-design-response.md`，修订 v1.12，进入 **M4-R2**。
- 若 M4-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不自动进入第 4 轮。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-R1 | 2026-11-24 | v1.11 `3d2df7…` | 不通过 | 4 | 修订 v1.12，进入 M4-R2 |
