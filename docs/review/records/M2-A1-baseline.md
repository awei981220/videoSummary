# M2 Gate A R1 验收基线

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`34d6cfa`（测试环境隔离）；真实 LLM 证据提交 `fee6d4f`
> 设计基线：`docs/DESIGN.md` v1.7 @ `sha256:161e3918f565e1b5c9cf7957dad0bd43776e9d70b41172d1623cb7533af80218`
> 轮次：**M2-A1 / 3**（Gate A 第 1 轮）

## 1. 输入与产物

- M1 真实任务目录：`.acceptance/m1/bv1c-out/`（BV1cAyYzxEaT，810.453s，375 句）。
- M2 补摘要命令：`PYTHONPATH=src python -m videosummary.cli resume .acceptance/m1/bv1c-out`。
- 真实 LLM：`base_url=https://api.minimax.cn/v1`、`model=MiniMax-M3.1-Flash`、`max_tokens=16384`；api_key 仅在 `~/.videosummary/config.toml`，不入库/证据。

## 2. 测试结果

完全权限下：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
48 passed in 20.04s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 48 tests in 19.586s
OK
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests -p "test_summarize*.py" -v
Ran 10 tests in 14.462s
OK
```

`compileall` 通过。

## 3. 实际产物哈希

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `summary.md` | 4267 | `af6bc060c89bd89ed3d12efd67e3227f247067f3499b342b95d02b8f2f8ee5dd` |
| `run.json` | 789 | `5cdc9b7d7c3b022c7e5dbff90f031687134e8c832c53af7c9661413e66e6550b` |
| `job.json` | 392 | `14b2e0d68a6fbb14c2510a9adae2786e09c8a2c6db1158e13a850b2228e839be` |
| `summary/summary_key.json` | 262 | `b4d7b5e8fc99dbc1275a45e98256a0f5bc5e9586da9b5f8e9152c844ca79fd1c` |
| `summary/part_0000.json` | 577 | `30fd4a31c30b654cf82474f8e3434046e5883b8ef4c7f20b84d632a98a036dc5` |
| `summary/part_0001.json` | 594 | `7b76c664f81f943bcbb0b6055b4de7d869361a73fc668fb2d5579b3d073cc122` |

证据副本 `summary.md`/`run.json`/`job.json` 与实际产物逐字节一致。

## 4. 关键校验

- `validate_sections(summary.md)`：True；六段标题齐全、顺序正确、正文非空。
- `summary_key` 与重新计算的 `OpenAICompatSummarizer.summary_key(transcript_hash)` 相等。
- 2 个 partial 的 `key` 与重新计算的 `_partial_key(slice)` 相等。
- `run.json.llm_model = "MiniMax-M3.1-Flash"`；`job.json stage=done`、`error=null`。
- 任务目录文本产物（json/txt/md）扫描 `api_key`/`Authorization`/`Bearer`/`sk-` 均 0 命中。
- 上游 `source.mp4`/`audio.wav`/chunks/asr 的 size+mtime 与 M1 验收时一致（未重做）。

## 5. 环境

| 项 | 值 |
|---|---|
| 当前评审 Python | 3.14.6 |
| 真实 LLM 运行 Python | 3.13.13（venv） |
| 真实 LLM 调用 | 3 次（2 map + 1 reduce），约 100s |
| `.tmp` 残留 | 0 |

## 6. 说明

- 本轮只评审 Gate A 证据；M2 设计/代码门已通过。
- `v2s` 入口当前不在 PATH；真实证据使用 `python -m videosummary.cli`（同一 main），见验收报告 AR-M2-01。
