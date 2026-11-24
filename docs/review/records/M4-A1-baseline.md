# M4 Gate A R1 验收基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`2dad53a`（M4 Gate A 证据）；修复 `65d0878`（CR-M4-04）
> 设计基线：`docs/DESIGN.md` v1.12 @ `sha256:832e456ecac9ac979909c5771cde1a59bb2bf1766dcb2c7e77ebce10603d0c9b`
> 轮次：**M4-A1 / 3**（Gate A 第 1 轮）

## 1. 输入与证据

- 证据目录：`docs/review/records/evidence/m4/`
- 真实任务：`20261124-175424-prsq`，B 站 BV1cAyYzxEaT，810.453s，375 句。
- 服务命令：`PYTHONPATH=src python -m videosummary.cli serve --host 127.0.0.1 --port 8321`
- 浏览器：内置浏览器打开 `http://127.0.0.1:8321/` 提交 URL。
- CR-M4-04 构造任务：`20261124-180000-gate`（summary 失效）。

## 2. 测试结果

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
79 passed, 1 warning in 21.98s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 79 tests in 19.919s
OK
```

`compileall` 通过。M1–M3 的 65 个用例包含在内。

## 3. 证据文件

| 文件 | 说明 |
|---|---|
| `01-submitted-downloading.png` | 声称 submitting/downloading |
| `02-transcribing.png` | 声称 transcribing |
| `03-invalid-summary-buzhaiyao-button.png` | 失效 summary 的“补摘要”按钮 |
| `04-resume-done.png` | 补摘要后 done |
| `gate-a-stage-poll.log` | 阶段轮询（17:56:11 summarizing、17:56:41 summarizing、17:57:11 done） |
| `gate-a-resume-poll.log` | 补摘要轮询（summarizing/done） |
| `gate-a-summary.md` | 真实摘要产物副本（六段） |
| `gate-a-transcript-head.txt` | 逐字稿前 20 行 |
| `gate-a-job.json` | 终态 job.json |

## 4. 环境

| 项 | 值 |
|---|---|
| OS | Windows 11 |
| Python | 3.13.13（真实服务）；3.14.6（评审测试） |
| 真实 LLM | MiniMax-M3.1-Flash |
| 服务 | 127.0.0.1:8321 |

## 5. 说明

- 本轮只复核 Gate A 证据；M4 代码在 C2 已通过（79 测试）。
- 证据截图与轮询日志不足以覆盖 §6.4B 的浏览器进度/结果验收，详见验收报告。
