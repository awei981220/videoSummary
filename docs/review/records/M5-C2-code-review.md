# M5 Gate C R2 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `02ef1f7`：M5-C1 的 4 条修复 |
| 基线 | `M5-C2-baseline.md`；设计 v1.15 `ed0e5f…` |
| 轮次 | **M5-C2 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（2 个 Minor 条件） |
| 结论 | **通过**：CR-M5-01/02 已修复；96 个测试通过 |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（`02ef1f7`） | 说明 |
|---|---|---|---|
| CR-M5-01 EventSink writer 锁 | `CLOSED` | `events.py:73-88` | `self._writer(full)` 及 try/except 整体移入 `with self._lock`；writer 严格串行。8 线程复现 `writer_max_concurrent=1`。 |
| CR-M5-02 200 非法响应无事件 | `CLOSED` | `openai_compat.py:401-411` | `resp.json()["choices"][0]` 包 try；捕获 `(ValueError, KeyError, IndexError, TypeError, AttributeError)`，发 `giveup` + `error_kind="invalid_response"`，抛受控 RuntimeError；复现 `invalid_response=True`。 |
| CR-M5-03 并发用例 | `CLOSED` | `tests/test_events.py:290-304` | `map_workers=4` + slow writer，断言最大在飞 writer=1、任务 done；修复前可复现失败。 |
| CR-M5-04 malformed 200 用例 | `CLOSED` | `tests/test_events.py:307-330` | 新增非法 JSON 与缺 choices 两用例，断言 giveup/invalid_response、日志无响应体。 |

## 2. 测试

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
96 passed, 1 warning in 32.13s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 96 tests in 31.363s
OK
```

- `compileall` 通过。
- M1–M4 的 79 个历史用例包含在 96 个中并通过。
- 新增 3 用例均通过；修复前 writer 并发现象已被覆盖。

## 3. 剩余 Minor（Gate A 条件）

### CR-M5-05 [Minor] `invalid_response` 是设计 v1.15 `error_kind` enum 外的新值

- **依据**：`src/videosummary/summarize/openai_compat.py:405` 使用 `error_kind="invalid_response"`；`docs/DESIGN.md:386` 的 enum 原文为 `timeout / http_429 / http_5xx / transport / http_4xx`。
- **观察**：代码语义合理（HTTP 200 但响应结构非法，不属于 transport/timeout/http_*），M5-C1 报告也允许“补 invalid_response 或归入 transport”。但设计文档未收录该值，形成实现/契约漂移。
- **影响**：A2/B 的 `error_kind` 断言与设计 enum 不一致；后续按 enum 解析的分析工具会漏掉该值。
- **请求动作**：在 DESIGN v1.16（或 Gate A 前勘误）把 `invalid_response` 加入 enum；或改用 `transport` 归类。代码逻辑不需要回退。
- **状态**：`OPEN`（Minor）

### CR-M5-06 [Minor] 并发用例只验证 writer 最大并发=1，未验证 events.log 行完整/seq

- **依据**：`tests/test_events.py:290-304` 的 `slow_writer` 只统计 `inflight`，不写/解析 events.log，也不断言 `seq` 单调/行可解析；`test_default_path_auto_wiring` 虽走并发，但未检查日志文件。
- **观察**：锁修复已由 writer 串行断言 + 8 线程复现覆盖；但“并发写后文件行完整、seq 与行序一致”没有直接测试。设计 DR-M5-09 的目标包含“每行一次追加写/seq 排序”。
- **影响**：未来 writer 实现调整仍可能破坏行完整性而测试不报。
- **请求动作**：Gate A 或后续补一条 `map_workers=4` + 默认 events.log 的解析/seq 断言；不要求本轮代码回退。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- EventSink writer 锁覆盖，行序与 seq 一致；异常旁路保持。
- 200 非法 JSON/缺 choices 会留 `giveup` 事件，错误文本不含响应体。
- 429 Retry-After（秒/HTTP-date/无头）、map/reduce、默认 summarizer 接线、failed 终态、run.json 失败、4xx 脱敏、半行容错均通过。
- 96 测试 + compileall 通过；M1–M4 无回归。
- 3 个新增用例针对 C1 的两个 Major，修复前可复现、修复后通过。

## 5. 结论与下一动作

- 阻断项：Blocker 0，Major 0，Minor 2（CR-M5-05/06）。
- 结论：**M5 Gate C R2 通过**。M5 代码可进入 Gate A；两个 Minor 作为 Gate A/文档同步条件。
- 下一动作：
  1. 更新 DESIGN 的 `error_kind` enum（CR-M5-05）；
  2. 执行 M5 Gate A：真实 `v2s resume` events.log → timeout=1 失败 → 恢复 resume；
  3. 核对 LLM map/reduce 事件、`run_id/seq`、failed 行、run.json、日志无密钥/响应体；
  4. 证据归档 `docs/review/records/evidence/m5/`。
- 若 Gate A 发现真实路径问题，退回编码方修，不重开设计门。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-C1 | 2026-12-07 | `c433cba` | 不通过 | 2 | 修复 |
| M5-C2 | 2026-12-07 | `02ef1f7` | **通过（2 Minor）** | 0 | M5 Gate A |
