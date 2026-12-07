# M5-C1 Gate C 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M5-C1-code-review.md`（基线 `c433cba`）
> 修复提交：`02ef1f7`（fix(M5): Gate C R1 修复——事件写串行化 + 200非法响应留痕）
> 日期：2026-12-07

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| CR-M5-01 | 接受并修改 | `events.py:73-88`：writer 原在锁外；docstring `:11` 承诺“map 并发下 EventSink 内部加锁” | `src/videosummary/events.py:73-88`：`self._writer(full)`（含 try/except 旁路）整体移入 `with self._lock` 内（`:85`），`forward` 转发仍在锁外 | 新增并发用例复现并验证，见 §3 测试 1 |
| CR-M5-02 | 接受并修改 | `openai_compat.py:401` 原句 `choice = resp.json()["choices"][0]` 在 transport try/except 之外；设计 `docs/DESIGN.md:386`“每次 LLM 请求结束发一条” | `src/videosummary/summarize/openai_compat.py:401-411`：200 分支解析包 try，捕获 `(ValueError, KeyError, IndexError, TypeError, AttributeError)` → 发 `giveup` 事件（`error_kind="invalid_response"`）→ 抛 `RuntimeError("LLM 响应解析失败（{location}，HTTP 200 但响应结构非法）")` | 新增 2 个用例验证，见 §3 测试 2/3 |
| CR-M5-03 | 接受并修改 | `_summarizer` 默认 `map_workers=1`，并发写无覆盖 | `tests/test_events.py:290-304` 新增 `test_concurrent_map_writer_serialized` | 见 §3 测试 1 |
| CR-M5-04 | 接受并修改 | FakeTransport 无 200 非法 body / 缺字段用例 | `tests/test_events.py:307-330` 新增 `test_malformed_200_json`、`test_200_missing_choices`；`FakeResp` 增加 `raw_text` 参数（`:51-62`），`FakeTransport` 支持 action 直接为 `FakeResp`（`:96-97`） | 见 §3 测试 2/3 |

## 2. 不接受项的理由

无。4 条 Finding 全部接受。

补充说明（非异议，提请评审方复核确认）：

- **`error_kind="invalid_response"` 是设计 enum 外的新值**。评审报告 CR-M5-02 请求动作原句：“发 `giveup` 事件并带受控 `error_kind`（需补 `invalid_response` 或归入 transport）”——编码方选择了评审方预批的“补 `invalid_response`”方案。该值语义：HTTP 请求已成功（200），但响应体非法/缺字段，不归入 transport/timeout/http_*。若评审方认为应回写进 `docs/DESIGN.md` 的 error_kind 枚举，编码方可在下一轮同步设计文档。

## 3. 修改摘要（本轮）

- 设计文档：无变更（仍为 v1.15）。
- 代码：
  - `src/videosummary/events.py`：`emit()` 中 writer 调用移入锁内（9 行差异）；行为变化——map 并发下 writer 严格串行，行序与 seq 一致；兼容性——单线程路径无变化。
  - `src/videosummary/summarize/openai_compat.py`：200 响应解析异常路径新增 giveup 事件 + RuntimeError（13 行差异）；行为变化——原来 JSONDecodeError/KeyError 直接冒泡且无事件，现在先留痕再以受控文案抛出；错误文案不含响应体（脱敏保持）。
- 测试：`tests/test_events.py` 新增 3 个用例（+59 行），修复自身漏 `import time` 一处：
  1. `test_concurrent_map_writer_serialized`：`map_workers=4` + 慢 writer（`time.sleep(0.01)`）统计在飞 writer 数，断言 `max == 1`（锁串行化）且任务 `done`。
  2. `test_malformed_200_json`：`FakeResp(200, raw_text="{broken-json")` → 断言抛出含“响应结构非法”、events.log 恰 1 条 `giveup` 且 `error_kind="invalid_response"`、日志全文无 `broken-json`（无响应体泄漏）。
  3. `test_200_missing_choices`：`FakeResp(200, {})` → 同样断言 `giveup`/`invalid_response`。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（4/4 接受并修改）
- [x] 修改后有可复现命令与输出（见下）
- [x] 单元测试通过：`PYTHONPATH=src .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` → **96 passed**（其中 `tests/test_events.py` 17 项，含 3 个新用例）
- [x] 编译检查通过：`PYTHONPYCACHEPREFIX= .venv/Scripts/python.exe -m compileall -q src tests` → OK
- [x] 相关端到端/复现脚本通过：新并发用例在修复前可复现失败（`max_inflight=14 != 1`，writer 并发进入），修复后 `max == 1`
- [x] 非目标未被引入：未改动 ASR/分段/存储/CLI 行为；`invalid_response` 仅限新增异常路径；无新增依赖、无网络行为变化

验证输出（2026-12-07，本机 `.venv`）：

```text
$ PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_events.py -q -p no:cacheprovider
17 passed in 11.26s

$ PYTHONPATH=src .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
96 passed, 1 warning in 30.16s
```

## 5. 请求

请评审方按 M5-C2 复审：重点复核 CR-M5-01 锁范围（`events.py:73-89`）、CR-M5-02 异常分类与 `invalid_response` 新值、3 个新用例的充分性。复审范围按流程限于本轮 4 条 Finding 及其修改引入的回归。
