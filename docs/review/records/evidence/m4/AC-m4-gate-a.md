# M4 人工验收记录（§6.4B 人工验收单，Gate A）

> 提交方：编码方 ｜ 日期：2026-11-24 ｜ 对应验收单：`docs/DESIGN.md` v1.12 §6.4B
> 运行目录：`~/.videosummary/jobs/`（真实 jobs 根）；大产物（音视频/WAV）不入库，仅文本证据归档于本目录

## 1. 输入

- **视频 URL**：https://www.bilibili.com/video/BV1cAyYzxEaT（M1 验收同一片源，元数据时长 810.453s ≈ 13.5 分钟；另一候选 BV1asyGzSEUE 1415s 且完整流需登录态，弃用）
- **提交方式**：内置浏览器打开 `http://127.0.0.1:8321/` → 表单填入 URL → 点击「提交任务」（非 API 直调）
- **任务 ID**：`20261124-175424-prsq`

## 2. 环境

| 项 | 值 |
|---|---|
| OS | Windows 11 |
| Python | 3.13.13（`~/.cache/video-to-summary/venv`） |
| FunASR / torch | 已就位于选定解释器（`v2s doctor` 全 OK） |
| ffmpeg/ffprobe/yt-dlp | `~/.cache/video-to-summary/bin/` |
| LLM | MiniMax-M3.1-Flash（`~/.videosummary/config.toml`，密钥不入库） |
| 服务 | `PYTHONPATH=src python -m videosummary.cli serve --host 127.0.0.1 --port 8321` |

## 3. 过程时间线（证据：`gate-a-stage-poll.log`）

> 时间线修正（AR-M4-04）：轮询脚本于 **17:56:11** 才启动（提交后先做了 60s 前台等待），
> 故 `gate-a-stage-poll.log` 仅覆盖 summarizing→done；17:54:24（提交时刻，来自任务 ID 时间戳）
> 与 17:55:30（transcribing，来自当轮前台 API 查询输出）为人工记录，不在轮询日志内。
> 从提交到终态的完整覆盖日志见 A2 补证 `gate-a2-stage-poll.log` 与 `gate-a2-sse-stream.log`。

```text
17:54:24  浏览器提交 → queued
          → downloading（页面实时显示「downloading：<URL>」，截图 01）
17:55:30  transcribing（轮询首次观测；截图 02）
17:56:11  summarizing
17:57:11  done（progress=1.0）—— 全程约 2 分 47 秒，无人工干预
```

补摘要入口验证（CR-M4-04，构造任务 `20261124-180000-gate`，证据：`gate-a-resume-poll.log`）：

```text
复制真实任务目录 → summary.md 覆写为垃圾文本（存在但失效）
18:01:0x  浏览器打开该任务 → 「补摘要」按钮出现（截图 03；按钮 hidden=false）
18:01:17  点击「补摘要」→ resume 入队 → summarizing（仅摘要阶段）
18:01:47  done；summary.md 被重建为六段式有效摘要
          重新打开任务 → 按钮恢复隐藏（hidden=true，截图 04）
```

## 4. 期望 → 实际 → 判定（§6.4B 验收点）

| 验收点 | 期望 | 实际 | 判定 |
|---|---|---|---|
| 仅回环监听（DR-M4-01） | 不验收远程访问 | `netstat`：`TCP 127.0.0.1:8321 LISTENING`，无其他绑定 | ✅ |
| 三步操作无报错 | 提交 URL → 观察进度 → 读产物 | 浏览器表单提交 201；全程无页面报错/alert | ✅ |
| 进度事件与阶段一致 | SSE 推送与阶段同步 | 页面状态随 queued→downloading→transcribing→summarizing→done 实时变化（快照+轮询日志互证） | ✅ |
| 终态后无持续重连/重复请求（DR-M4-02） | 收到终态关闭流 | 页面 JS 验证 `eventSource === null`（done 后求值）；页面阶段停留 done 无闪烁 | ✅ |
| 逐字稿/摘要可读 | 产物可打开 | 「查看逐字稿」显示带时间戳正文（`[00:00:00] 十一月二十日晚上…`）；「查看摘要」显示六段式（概览/要点/脉络/细节/观点/行动，MiniMax 真实生成） | ✅ |
| 任务目录布局与 CLI 一致 | `<jobs根>/<job_id>/` | 目录含 `job.json / run.json / source/ / audio.wav / chunks/ / asr/ / transcript.json / transcript.txt / summary/（part_*.json + summary_key.json）/ summary.md`，与 CLI 产物布局一致 | ✅ |
| CR-M4-04 补摘要入口（R2 条件项） | 失效摘要显示「补摘要」，点击可补 | `artifacts.summary_valid`：失效 False → 重建后 True；按钮出现/点击/重建/消失全链路通过；resume 期间 `audio.wav`/`transcript.json` mtime 不变（仅跑 summarize，DR-M4-03） | ✅ |

## 5. 证据清单（本目录）

| 文件 | 内容 |
|---|---|
| `01-submitted-downloading.png` | 提交后页面（AR-M4-01：经复核未入镜任务/阶段，仅作提交流程参考；有效阶段截图见 A2 的 09/10/11） |
| `02-transcribing.png` | 转写期页面（同上，阶段画面以 A2 的 `11-a2-transcribing.png` 为准） |
| `03-invalid-summary-buzhaiyao-button.png` | 失效摘要任务显示「补摘要」按钮 |
| `04-resume-done.png` | 补摘要完成后 done 页面 |
| `gate-a-stage-poll.log` | 主任务阶段轮询（30s 间隔，含时间戳） |
| `gate-a-resume-poll.log` | 补摘要任务阶段轮询 |
| `gate-a-summary.md` | 真实摘要产物副本（六段式） |
| `gate-a-transcript-head.txt` | 逐字稿前 20 行（全文 375 句） |
| `gate-a-job.json` | 任务状态终态快照 |

## 6. 说明

- 构造任务 `20261124-180000-gate` 为证据采集临时副本，证据归档后已从 jobs 根删除；真实任务 `20261124-175424-prsq` 保留。
- 转写结果与 M1 同片源证据互洽（375 句，M1 为 375/381/6 口径）。
- 服务与浏览器标签页已在验收后关闭；复现命令见 §2。
