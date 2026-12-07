# M5 Gate A R1 验收基线

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应提交：`58b1298`（M5 Gate A 证据）；代码 `ba9dc6d`；设计 v1.16
> 设计基线：`docs/DESIGN.md` v1.16 @ `sha256:1153d8b99a86bb35235eff45f2f3f9c72f1b425c8f31207108bdc96406d82c8f`
> 轮次：**M5-A1 / 3**（Gate A 第 1 轮）

## 1. 输入与证据

- 证据目录：`docs/review/records/evidence/m5/`
- 真实任务：`~/.videosummary/jobs/20261207-170842-5uho`（B 站 BV139bD6gEa8，2677.7s，5 audio chunks / 1155 句）
- 6 个 run：1 基线 + 5 次验收 resume（`20261207-121611-790e` … `20261207-131414-514c`）
- LLM：MiniMax-M3.1-Flash；用户配置 `timeout_seconds=180`、`max_tokens=16384`、`max_retries=3`
- 代码：`ba9dc6d`（M5 C2 条件闭环：DESIGN v1.16 + 并发日志完整性用例）

## 2. 测试

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
97 passed, 1 warning in 31.52s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 97 tests in 30.550s
OK
```

`compileall` 通过。M1–M4 的 79 个历史用例包含在内。

## 3. 关键证据

| 文件 | 内容 |
|---|---|
| `phase0-events.log` / `phase0-mtimes.txt` | 基线 6 行事件、产物 mtime |
| `phase1-resume-reuse.log` | 全缓存复用 resume（0 LLM 事件、done） |
| `phase2-events.log` / `phase2-mtimes-*` | 缺第 7 片：map 7/7；reduce 3×180s 超时后第 4 次成功；前 6 片 mtime 不变 |
| `phase3-timeout-fail.log` / `phase3-events.log` / `phase3-run.json` | 1s timeout：3 retry + giveup，failed，失败定位片 6/7 |
| `phase4a-empty-content-events.log` / `phase4a-run.json` | 空内容 giveup（额外真实 provider 行为） |
| `phase4b-resume-recover.log` | 恢复 180s → map 66.9s + reduce 34.7s → done |
| `final-events.log` / `final-run.json` / `final-job.json` | 50 行、6 run_id、12 LLM 事件；最终 done |

## 4. 环境

| 项 | 值 |
|---|---|
| OS | Windows 11 |
| Python | 3.13.13（选定解释器） |
| 真实 LLM | MiniMax-M3.1-Flash |
| 代码 HEAD | `ba9dc6d`（证据提交 `58b1298`） |

## 5. 说明

- 本轮只复核 M5 §6.5B 人工验收；A 自动化 97 用例已在 C2 通过。
- 证据为真实任务/真实 LLM；未在评审环境重跑真实 API。
