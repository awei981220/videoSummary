# M4 Gate A R2 验收基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`9c6a4f6`（M4-A2 补证）；代码 `65d0878`
> 设计基线：`docs/DESIGN.md` v1.12 @ `sha256:832e456ecac9ac979909c5771cde1a59bb2bf1766dcb2c7e77ebce10603d0c9b`
> 轮次：**M4-A2 / 3**（Gate A 第 2 轮）

## 1. 输入与证据

- 证据目录：`docs/review/records/evidence/m4/`
- A2 新增：`05-11` 截图、`gate-a2-stage-poll.log`、`gate-a2-sse-stream.log`、`gate-a2-netstat.txt`、`gate-a2-console-eventsource.txt`、`gate-a2-post-response.json`、`AC-m4-gate-a2.md`
- 真实任务：`20261124-181745-l2l8`、`…182645-rve7`；A1 的 `…175424-prsq`。
- 代码：`65d0878` 后无改动（CR-M4-04 artifacts `summary_valid`）。

## 2. 测试

```text
pytest: 79 passed
unittest: 79 OK
compileall: 通过
```

M4 C2 的 79 用例基线不变。

## 3. 关键证据

| 文件 | 内容 |
|---|---|
| `gate-a2-sse-stream.log` | curl SSE 全程：snapshot(queued) → downloading → normalizing → segmenting → progress(transcribing) → summarizing → done |
| `gate-a2-stage-poll.log` | 10s 轮询，覆盖 transcribing/summarizing/done |
| `gate-a2-netstat.txt` | `TCP 127.0.0.1:8321 LISTENING` |
| `gate-a2-console-eventsource.txt` | `eventSource === null` → `true` |
| `gate-a2-post-response.json` | POST 201 响应 `stage=queued` |
| `07-a2-transcript-view.png` | 浏览器逐字稿正文 |
| `08-a2-summary-view.png` | 浏览器六段摘要正文 |
| `09/10/11` | 声称 downloading/segmenting/transcribing 的截图 |

## 4. 说明

- 本轮只复核 A1 的 4 条；截图 09/10/11 与 AC 描述存在可见性/内容差异，详见验收报告。
- M4 Gate A 尚未收口。
