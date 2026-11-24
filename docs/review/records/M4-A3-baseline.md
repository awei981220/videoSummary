# M4 Gate A R3 验收基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`78460d1`（M4-A3 补证）；代码 `6c84613`（CSS）+ `231cbe5`（转写进入事件）
> 设计基线：`docs/DESIGN.md` v1.12 @ `sha256:832e456ecac9ac979909c5771cde1a59bb2bf1766dcb2c7e77ebce10603d0c9b`
> 轮次：**M4-A3 / 3**（Gate A 第 3 轮，最后一轮）

## 1. 输入与证据

- 证据目录：`docs/review/records/evidence/m4/`
- A3 新增：`12-a3-downloading.png`、`13-a3-transcribing.png`、`14-a3-segmenting.png`、`15-a3-done.png`、`gate-a3-sse-stream.log`、`AC-m4-gate-a3.md`
- 代码：`6c84613` CSS；`231cbe5` 转写进入 SSE 事件。
- 任务：`20261124-184530-ya79`、`20261124-185106-cm6u`。

## 2. 测试

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
79 passed, 1 warning in 22.94s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 79 tests in 21.783s
OK
```

`compileall` 通过。M1–M3 的 65 个用例包含在内。

## 3. 关键证据

| 文件 | 内容 |
|---|---|
| `12-a3-downloading.png` | 列表首行 downloading；详情标题 ya79 + downloading URL |
| `13-a3-transcribing.png` | 列表首行 transcribing；详情 cm6u + `transcribing（0%）：转写中，共 2 块…` |
| `14-a3-segmenting.png` | 详情 ya79 + `segmenting：2 块…`（采集时列表已 transcribing，见报告 Advisory） |
| `15-a3-done.png` | 详情 cm6u + done（100%）+ 查看按钮 |
| `gate-a3-sse-stream.log` | transcribing→summarizing→done |
| `gate-a2-sse-stream.log` | queued→downloading→normalizing→segmenting→transcribing→summarizing→done |
| `07/08-a2-*` | 逐字稿/六段摘要正文 |
| `gate-a2-netstat/console` | 仅回环、eventSource null |

## 4. 说明

- A3 为 Gate A 最后一轮；本轮只复核 AR-M4-01/05/06。
- 14 的“列表 transcribing / 详情 segmenting”为修复前滞后帧，AC 已如实说明；权威 segmenting 证据为 `gate-a2-sse-stream.log`。
