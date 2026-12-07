# M5 Gate C R2 代码评审基线

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应提交：`02ef1f7`（M5-C1 修复）；响应 `0dc483d`
> 设计基线：`docs/DESIGN.md` v1.15 @ `sha256:ed0e5f669d80d3cfb1f161948584cd6933b5c1ccd4f9280b63dcab35ec6a5f80`
> 轮次：**M5-C2 / 3**（Gate C 第 2 轮）

## 1. 变更范围

```text
git diff --name-only 8e7b47c..02ef1f7
src/videosummary/events.py
src/videosummary/summarize/openai_compat.py
tests/test_events.py
docs/review/records/M5-C1-code-response.md
```

- 修复 CR-M5-01（EventSink writer 锁覆盖）、CR-M5-02（200 非法响应留痕）、CR-M5-03/04（新增 3 用例）。
- M5 设计 v1.15 未变；M1–M4 未改。

## 2. 测试结果

完全权限下：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
96 passed, 1 warning in 32.13s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 96 tests in 31.363s
OK
```

`compileall` 通过。96 个用例含 M1–M4 的 79 个、M5 的 17 个（含 3 个新增）。

## 3. 关键验证

- EventSink writer 并发复现（修复后）：8 线程并发 `stage_event`，`writer_max_concurrent = 1`。
- 200 非法 JSON 复现（修复后）：抛 `RuntimeError`，事件为 `giveup` + `error_kind="invalid_response"`，无响应体。
- `test_concurrent_map_writer_serialized`、`test_malformed_200_json`、`test_200_missing_choices` 均通过。

## 4. 环境

| 项 | 值 |
|---|---|
| git HEAD | `0dc483d`；代码 `02ef1f7` |
| OS / Python | Windows / 3.14.6 |
| 真实 LLM | M5 Gate A 尚未执行 |
| M5 测试 | 96 用例 |

## 5. 说明

- 本轮只复核 C1 的 4 条及修复回归；不扩展新范围。
- 真实 `events.log`/超时/恢复的人工验收留 M5 Gate A。
