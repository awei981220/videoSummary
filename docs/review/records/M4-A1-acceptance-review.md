# M4 Gate A R1 验收评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M4 §6.4B 真实服务/浏览器验收证据 |
| 基线 | `M4-A1-baseline.md`；设计 v1.12；代码 `65d0878`；证据 `2dad53a` |
| 轮次 | **M4-A1 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：代码/自动化通过，但浏览器进度与读取结果的证据不足（2 Major + 2 Minor） |

## 1. §6.4A 自动化

```text
pytest: 79 passed
unittest: 79 OK
compileall: 通过
```

- M1–M3 的 65 个历史用例包含在内。
- M4 12 个 Web 用例覆盖 API/SSE/串行/重启/失败/静态页/密钥；CR-M4-04 的 `summary_valid` 已落地。
- 判定：**通过**。

## 2. §6.4B 人工验收

### AR-M4-01 [Major] 浏览器 downloading/transcribing 进度证据不足

- **依据**：`AC-m4-gate-a.md:23-31` 声称 17:54:24 queued/downloading、17:55:30 transcribing；但：
  - `gate-a-stage-poll.log` 只有 3 行：`17:56:11 summarizing`、`17:56:41 summarizing`、`17:57:11 done`，没有 queued/downloading/transcribing；
  - `01-submitted-downloading.png` 与 `02-transcribing.png` 只显示表单，任务列表/详情区域为空，看不到任务、阶段或 URL；
  - 没有 SSE 事件日志/浏览器 Network 记录，无法证明页面由 SSE 实时推进。
- **观察**：AC 的时间线与截图/日志不一致；“页面状态随 queued→downloading→transcribing→summarizing→done 实时变化”未被证据支持。
- **影响**：D-16“浏览器看进度”未验收；SSE 真实浏览器行为（含终态关闭）没有可复现记录。
- **请求动作**：重新跑一次浏览器任务，截图必须包含任务标题/阶段（downloading、transcribing 各一张），并提供从 queued 开始的完整轮询日志或浏览器 SSE/Network 日志；不要用事后 API 轮询替代 SSE 证据。
- **状态**：`OPEN`

### AR-M4-02 [Major] 浏览器读取逐字稿/摘要的证据不足

- **依据**：`AC-m4-gate-a.md:51` 声称“查看逐字稿/查看摘要显示…”，但 `03/04` 截图只显示 done 卡片与按钮，没有正文；`gate-a-summary.md`/`gate-a-transcript-head.txt` 是产物文件副本，不是浏览器渲染结果。
- **观察**：无法从证据确认“查看逐字稿/摘要”按钮确实渲染出带时间戳正文与六段式摘要。
- **影响**：D-16“浏览器读结果”未验收；与 M4 B 的“逐字稿/摘要可读”不符。
- **请求动作**：补两张截图——点击“查看逐字稿”后显示前若干句、点击“查看摘要”后显示六段；或归档浏览器 DOM/console 证据。
- **状态**：`OPEN`

### AR-M4-03 [Minor] `netstat`/`eventSource===null` 声明没有原始输出

- **依据**：`AC-m4-gate-a.md:47`、`:50` 声称 `netstat` 仅 127.0.0.1 与 `eventSource === null`，证据目录没有对应命令输出/console 记录。
- **观察**：结论无法独立复核；代码层有 host 校验/`closeStream` 测试，但 B 记录应可复现。
- **请求动作**：归档 `netstat -ano | findstr :8321` 输出，以及浏览器 console 的 `eventSource === null` 结果（截图/文本）。
- **状态**：`OPEN`（Minor）

### AR-M4-04 [Minor] 阶段轮询时间线与日志不一致

- **依据**：`AC-m4-gate-a.md:26-30` 的时间线（17:54:24/17:55:30）与 `gate-a-stage-poll.log` 的首行 17:56:11 不一致。
- **观察**：日志未覆盖下载/转写阶段；至少应说明轮询从 17:56:11 才开始，或补全更早日志。
- **请求动作**：补全日志或修正 AC 时间线，保证“提交→阶段→done”完整可追溯。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- 真实任务 `20261124-175424-prsq` 终态 `done`，`job.json`/`run.json`/transcript/summary 齐全；375 句、六段摘要真实产物存在。
- CR-M4-04：`03` 显示“补摘要”按钮、`04` 补摘要后 done；API `summary_valid` 与静态页入口已落地。
- 仅回环 host、URL-only、id 校验、SSE 终态 close、XSS textContent 等代码契约由 79 测试覆盖。
- 服务命令、真实 B 站 URL、真实 LLM 调用均有记录。

## 4. 结论与下一动作

- 阻断项：Major 2（AR-M4-01/02），Minor 2（AR-M4-03/04）。
- 结论：**M4 Gate A R1 不通过**；M4 暂不收口。代码 C2 已通过，问题在验收证据，不需要改代码。
- 下一动作：编码方补采浏览器进度/结果截图与 SSE/Network 日志，归档后进入 **M4-A2**；不重开 M4 设计门/代码门。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-A1 | 2026-11-24 | `2dad53a` / v1.12 | 不通过 | 2（AR-M4-01/02） | 补证据，进入 M4-A2 |
