# M4 Gate A R2 验收评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M4 §6.4B A2 补证（AR-M4-01~04） |
| 基线 | `M4-A2-baseline.md`；设计 v1.12；代码 `65d0878`；证据 `9c6a4f6` |
| 轮次 | **M4-A2 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：AR-M4-02/03/04 已闭合；AR-M4-01 仍未满足，且新发现 UI 正常文本不可见（2 Major + 1 Minor） |

## 1. A1 发现复核

| Finding | 状态 | 复核依据 | 说明 |
|---|---|---|---|
| AR-M4-01 浏览器进度证据 | **仍 OPEN** | `09/10/11` 截图；`gate-a2-sse-stream.log` | SSE 日志已完整（curl queued→done），但浏览器截图仍看不到任务标题/阶段；见 §2。 |
| AR-M4-02 浏览器读结果 | `CLOSED` | `07-a2-transcript-view.png`、`08-a2-summary-view.png` | 逐字稿正文、六段摘要正文均可见，判定通过。 |
| AR-M4-03 netstat/console | `CLOSED` | `gate-a2-netstat.txt`、`gate-a2-console-eventsource.txt` | 仅 127.0.0.1 监听；`eventSource === null` 为 true。 |
| AR-M4-04 时间线/完整日志 | `CLOSED` | `gate-a2-sse-stream.log`、`gate-a2-stage-poll.log`、AC §3 注 | queued→done 全程有 SSE 记录，A1 时间线已加注。 |

## 2. 新发现

### AR-M4-05 [Major] 静态页正常文本（标题/任务名/阶段）白底白字，页面不可读

- **依据**：`src/videosummary/web/static/index.html:8` 只有 `:root { color-scheme: light dark; }`，未定义显式前景/背景色；实际截图 `09/10/11`（以及 `01/02`、`03/04`）中，`videoSummary` 标题、表单标签、任务 source、任务标题、阶段 detail 全部不可见，只有 `.stage-done` 的绿色文字和按钮可见。
- **观察**：`09-a2-downloading.png` 声称显示 `downloading：https://…` 与任务 ID，实际只显示表单 + 若干只有“done”的卡片；`10`/`11` 同样只有 done 卡片。页面在浅色截图中前景色与背景色重合，用户无法读取任务名、阶段和说明。
- **影响**：D-16“浏览器看进度/读结果”的页面可用性不成立；即使 SSE 后端正确，浏览器也看不清阶段。AR-M4-01 无法被当前截图证明。
- **请求动作**：在 CSS 中显式设置 `color`/`background`（浅色 + `prefers-color-scheme: dark` 两套，或固定浅色主题），确保标题/标签/任务 source/阶段 detail 可读；重新采集 `09/10/11`，画面必须能看清任务 ID、source、阶段文字；A3 复核。
- **状态**：`OPEN`

### AR-M4-01（续）[Major] 浏览器阶段截图仍无可读的 downloading/segmenting/transcribing

- **依据**：`09-a2-downloading.png`/`10-a2-segmenting.png`/`11-a2-transcribing.png` 只显示 done 卡片；`gate-a2-sse-stream.log` 是 `curl -N` 的服务端事件流，不是浏览器页面证据；`AC-m4-gate-a2.md:22-24` 声称截图含“详情标题 + 阶段”，与图像不符。
- **观察**：SSE 日志本身质量合格（snapshot→stage→progress→done），但它证明的是服务端 SSE，不证明浏览器页面渲染；D-16/B 要求“浏览器看进度”，当前截图不能替代。
- **影响**：AR-M4-01 未闭合；M4 B 的“进度事件与阶段一致”仍未被浏览器证据支持。
- **请求动作**：修复 AR-M4-05 的 CSS 后重采 `09/10/11`；每张截图必须包含任务 ID + 对应阶段文字（downloading/segmenting/transcribing）；可保留 SSE 日志作为服务端补充。
- **状态**：`OPEN`

### AR-M4-06 [Minor] AC 对截图的描述与图像内容不符

- **依据**：`AC-m4-gate-a2.md:22-26` 原句“详情标题 `20261124-182451-z82n` + `downloading：https://…`”“详情 `…rve7` + `segmenting：2 块…`”；实际截图无这些可见文字。
- **观察**：验收记录声称的可见内容未被截图支持；容易造成“已验收”误判。
- **请求动作**：修正 AC 描述或重采截图；以后按图像实际内容写判定。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- AR-M4-02：`07/08` 浏览器逐字稿/六段摘要正文可读，D-16“读结果”通过。
- AR-M4-03：netstat 仅回环、console `eventSource === null` 原始输出齐全。
- AR-M4-04：`gate-a2-sse-stream.log` 覆盖 queued→downloading→normalizing→segmenting→transcribing→summarizing→done；服务端 SSE 契约通过。
- CR-M4-04：`03/04` 补摘要按钮/重建链路已证据化；A2 无代码回退。
- 79 测试 + compileall 通过；M1–M3 回归未破坏。

## 4. 结论与下一动作

- 阻断项：Major 2（AR-M4-01、AR-M4-05），Minor 1（AR-M4-06）。
- 结论：**M4 Gate A R2 不通过**。AR-M4-02/03/04 已闭合；M4 仍未收口。
- 下一动作（A3，最后一轮）：
  1. 修 CSS 前景/背景，确保标题/任务名/阶段可读；
  2. 重采 downloading/segmenting/transcribing 三张浏览器截图，画面含任务 ID + 阶段；
  3. 修正 AC 截图描述；
  4. 保留 SSE/逐字稿/摘要/补摘要现有证据。
- 若 A3 仍无法提供可读浏览器阶段证据：按流程输出分歧摘要，不自动进入 A4。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-A1 | 2026-11-24 | `2dad53a` | 不通过 | 2 | 补证 |
| M4-A2 | 2026-11-24 | `9c6a4f6` | 不通过 | 2（AR-M4-01/05） | 修 CSS + 重采 A3 |
