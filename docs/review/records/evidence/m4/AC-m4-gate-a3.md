# M4 Gate A 补证记录（A3，响应 M4-A2 评审）

> 提交方：编码方 ｜ 日期：2026-11-24 ｜ 对应评审：`docs/review/records/M4-A2-acceptance-review.md`（AR-M4-01 续 / AR-M4-05 / AR-M4-06）
> 环境/命令同 `AC-m4-gate-a.md` §2；本轮含 2 处代码修复（见 §1），回归 79/79 双解释器通过
> 结论：**3 条 Finding 全部接受**，无异议项；另主动修复 1 个验收中发现的 SSE 事件粒度不一致

## 0. 错误认领

A2 记录中"编码方逐张目视复核"的声明不成立：09/10/11 截图的正文实为白底白字不可见（根因 AR-M4-05），
复核时误把隐约轮廓当作可读文字。本轮所有截图在归档前逐张重新验图（以图像实际内容为准描述）。

## 1. 代码修复（本轮新增 2 个提交）

| 修复 | 内容 | 验证 |
|---|---|---|
| AR-M4-05 CSS 白底白字 | `index.html`：body/input/button 显式前景背景（浅色 `#1f2328`/`#ffffff` 默认 + `prefers-color-scheme: dark` 媒体查询 `#e6e3df`/`#1b1d1f`）；此前仅声明 `color-scheme: light dark` 未定义颜色，渲染管线解析错 scheme 即白底白字 | `test_static_page` 新增 3 条断言（浅色背景/前景 + dark 媒体查询存在）；浏览器实测 computed style：dark 下 `color rgb(230,227,223)` / `background rgb(27,29,31)`；重采截图全部可读 |
| 附带修复：转写进入事件 | `pipeline.py`：`set_stage(TRANSCRIBING)` 后补发 `on_event(TRANSCRIBING, "转写中，共 N 块…")`。此前进入转写只写 job.json、完成时才发事件，SSE 详情区从 segmenting 直跳 summarizing（A2 截图 14 可见该滞后），与 §6.4B「进度事件与阶段一致」不符 | 修复后重采截图 13：详情区实时显示 `transcribing（0%）：转写中，共 2 块…`；79 用例回归通过 |

## 2. AR-M4-01（续）→ 重采完成

A3 重采截图（CSS 修复后，全部逐张验图确认可读）：

| 截图 | 任务 | 实际画面内容 |
|---|---|---|
| `12-a3-downloading.png` | `20261124-184530-ya79` | 列表首行 downloading；详情标题 `20261124-184530-ya79` + `downloading：https://…BV1cAyYzxEaT` |
| `13-a3-transcribing.png` | `20261124-185106-cm6u` | 列表首行 transcribing；详情 `20261124-185106-cm6u` + `transcribing（0%）：转写中，共 2 块…`（转写进入事件修复后实时推送） |
| `14-a3-segmenting.png` | `20261124-184530-ya79` | 详情 `…ya79` + `segmenting：2 块，每块 600s+5s 重叠`（修复前采集，详情区文案为 segmenting；见 §3 说明） |
| `15-a3-done.png` | `20261124-185106-cm6u` | 详情 `…cm6u` + `done（100%）：完成` + 查看逐字稿/查看摘要按钮；列表 5 个 done 任务 |

服务端事件流补充：`gate-a3-sse-stream.log`（ya79，挂接于 transcribing 起 → done，流由服务端关闭）；全阶段覆盖仍以 `gate-a2-sse-stream.log`（queued→done）为准。

## 3. 关于 segmenting 截图的如实说明

segmenting 阶段实测仅 1–3 秒（810s WAV 切 2 块），两轮 1s 轮询盯梢均未能在窗口内完成截图。
图 14 采集时刻任务实际已入 transcribing（修复前详情区滞后一帧，恰留住 segmenting 文案）。
该阶段的权威证据为 SSE 事件日志（`gate-a2-sse-stream.log` 第 10-11 行 `stage: segmenting, detail: "2 块，每块 600s+5s 重叠"`），图 14 佐证该文案在页面的可读渲染。若评审方要求"采集时刻与阶段严格同时"的 segmenting 截图，请示下，可再用一个任务尝试（不保证命中）。

## 4. AR-M4-05 / AR-M4-06 → 已闭环

- AR-M4-05：CSS 修复见 §1；12/13/14/15 全部可读。
- AR-M4-06：`AC-m4-gate-a2.md` §1 截图描述表已按图像实际内容更正（标注白底白字不可见 + 指向本轮重采图）。

## 5. 现状

- 本地新增提交：CSS 修复（`6c84613`）、转写进入事件修复（`231cbe5`）、A3 证据（本文件及截图）。
- 回归：venv 79/79 OK；托管 Python 79 OK（16 项环境跳过）。
- jobs 根保留 `…prsq`（A1）、`…l2l8`（A2 主）、`…rve7`（A2 SSE）、`…ya79`（A3）、`…cm6u`（A3）可复查；服务已停止。

## 6. 已知非阻断项（Advisory 登记，M4-A3 评审建议发布前记录）

- **AD-M4-A3-01**：`14-a3-segmenting.png` 为修复前滞后帧（采集时列表已 transcribing、详情区仍 segmenting）。segmenting 实测仅 1–3 秒，严格同帧截图不可强求，阶段权威证据为 `gate-a2-sse-stream.log`；该图仅证明 segmenting 文案渲染可读。转写进入事件已在 `231cbe5` 修复（图 13 为修复后实时效果）。
