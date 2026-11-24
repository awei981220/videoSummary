# M4 Gate A 补证记录（A2，响应 M4-A1 评审）

> 提交方：编码方 ｜ 日期：2026-11-24 ｜ 对应评审：`docs/review/records/M4-A1-acceptance-review.md`（AR-M4-01~04）
> 环境/命令与 `AC-m4-gate-a.md` §2 相同（同一 venv、同一 serve 命令、同一片源 BV1cAyYzxEaT）；代码自 `65d0878` 起无改动
> 结论：**4 条 Finding 全部接受**，本轮补采证据如下，无异议项

## 0. A2 轮任务清单（同一服务进程，127.0.0.1:8321）

| 任务 ID | 提交时刻 | 用途 | 现状 |
|---|---|---|---|
| `20261124-181745-l2l8` | 18:17:45 | A2 主任务：进度/终态/读产物截图 | 保留 |
| `20261124-182451-z82n` | 18:24:51 | downloading 阶段截图（09） | 证据归档后目录已删除（重复片源，磁盘卫生） |
| `20261124-182645-rve7` | 18:26:45 | SSE 全程落盘 + POST 响应报文 + segmenting 截图（10） | 保留 |
| `20261124-183003-6302` | 18:30:03 | transcribing 阶段截图（11） | 证据归档后目录已删除 |

## 1. AR-M4-01 [Major] 进度证据 → 已补

**阶段截图（均含任务 ID 标题与阶段文字，编码方逐张目视复核）**：

| 截图 | 任务 | 画面内容 |
|---|---|---|
| `09-a2-downloading.png` | `…z82n` | 列表首行 downloading；详情标题 `20261124-182451-z82n` + `downloading：https://…BV1cAyYzxEaT` |
| `10-a2-segmenting.png` | `…rve7` | 详情 `20261124-182645-rve7` + `segmenting：2 块，每块 600s+5s 重叠`；列表首行 transcribing |
| `11-a2-transcribing.png` | `…6302` | 详情 `20261124-183003-6302` + `transcribing（0%）`；列表首行 transcribing |
| `05-a2-summarizing.png` | `…l2l8` | 列表首行 summarizing |
| `06-a2-done.png` | `…l2l8` | 详情 done（100%）+ 查看逐字稿/查看摘要按钮 |

**从 queued 开始的完整流记录（`gate-a2-sse-stream.log`，任务 `…rve7`）**：`curl -N` 挂接 `/api/jobs/{id}/events` 全程落盘——`snapshot(queued)` → `stage: downloading` → `normalizing` → `segmenting` → `progress: transcribing（识别完成，共 386 句）` → `stage: summarizing`（×2：进行中/摘要完成）→ `event: done（progress=1.0）` 后**流由服务端关闭**（curl 自然退出，DR-M4-08）。

**补充证据**：
- `gate-a2-post-response.json`：`POST /api/jobs` 201 响应原始报文，`"stage":"queued"` + 时间戳（创建即 queued 的服务端权威记录；Worker 空闲时 queued 为亚秒级瞬时态，故以响应报文为准）；
- `gate-a2-stage-poll.log`：A2 期间 10s 间隔轮询日志（任务 `…l2l8` 18:18:03 transcribing → 18:23:09 done；`…z82n` 18:25:14 transcribing → 18:27:26 done）；
- 单 Worker 串行的真实佐证：18:26:44 任务 `…rve7` 已创建，但直到 `…z82n` done 前一直保持 `queued`（SSE 快照与 `GET /api/jobs` 列表互证）。

## 2. AR-M4-02 [Major] 读结果证据 → 已补

| 截图 | 内容 |
|---|---|
| `07-a2-transcript-view.png` | 任务 `…l2l8` 点「查看逐字稿」：页面渲染带时间戳正文（`[00:00:00] 十一月二十日晚上…` 起） |
| `08-a2-summary-view.png` | 同任务点「查看摘要」：页面渲染六段式（## 概览 / ## 要点 / …，MiniMax-M3.1-Flash 真实生成） |

两图均由编码方目视复核：正文非空、与产物文件一致。

## 3. AR-M4-03 [Minor] 原始输出 → 已归档

- `gate-a2-netstat.txt`：`netstat -ano | findstr :8321` 原始输出（18:17:22）——仅 `TCP 127.0.0.1:8321 LISTENING` 一行，无其他绑定；
- `gate-a2-console-eventsource.txt`：浏览器 console 求值 `eventSource === null` → `true`（done 后，18:23:46）；
- Network 捕获（提交前 start，终态后 stop）：100 条捕获窗口内全部为目标页 3s 间隔的 `GET /api/jobs` 列表轮询（by 设计），**无任何 `/events` 重连请求**——与 `eventSource === null` 互证 DR-M4-02（窗口大小限制，早期 POST/events 记录被挤出，故 SSE 证据以上述 curl 落盘为准）。

## 4. AR-M4-04 [Minor] 时间线不一致 → 已修正

- `AC-m4-gate-a.md` §3 已加注：A1 轮询脚本 17:56:11 才启动，17:54:24/17:55:30 为人工记录；01/02 截图描述已据实改为「未入镜阶段，仅作流程参考」；
- 从提交到终态的完整覆盖以本轮 `gate-a2-sse-stream.log`（queued→done 全事件）+ `gate-a2-stage-poll.log` 为准。

## 5. 已知限制（如实说明）

- 浏览器像素截图需面板可见：本轮由人工将右栏切至浏览器标签页后采集（DOM 操作不受影响）。
- 转写阶段在模型热态下仅约 40–90s，截图经 2s 轮询盯梢捕获（11）；下载阶段约 30s（09）。
- 任务 `…z82n`/`…6302` 目录已在证据归档后删除；`…prsq`（A1）、`…l2l8`（A2 主）、`…rve7`（SSE）保留于 `~/.videosummary/jobs/` 可供复查。
