# M5 Gate C R1 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `c433cba`：M5 EventSink/事件日志/重试/脱敏实现 |
| 基线 | `M5-C1-baseline.md`；设计 v1.15 `ed0e5f…` |
| 轮次 | **M5-C1 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：2 Major（EventSink 写锁未覆盖 writer；200 非法响应无 LLM 事件）+ 2 Minor |

## 1. 阻断项

### CR-M5-01 [Major] EventSink 的锁没有覆盖 `event_writer`，设计承诺的“内部加锁”未落实

- **依据**：`src/videosummary/events.py:73-88`：`with self._lock` 只包住 `seq`/`full` 构造（`:74-82`），`self._writer(full)` 在 `:84`、锁外；模块 docstring `:11` 原句“map 并发下 EventSink 内部加锁，每行一次追加写”。
- **观察**：map 并发时多个线程可同时进入 writer。用带 sleep 的 recording writer 复现：

  ```text
  writer_max_concurrent = 8
  ```

  默认 writer 每次 `path.open("a")` 写一行，多个文件句柄并发追加时行序/完整性没有被 EventSink 串行化；自定义 writer 也可能非线程安全。
- **影响**：events.log 行可能乱序/交错，M5 可观测性在并发摘要下不可靠；与 DR-M5-09 的“EventSink 内部加锁”不符。
- **请求动作**：把 `event_writer` 调用放进同一把锁（或使用专门的写线程/队列）；补 `map_workers>1` + 并发 writer 用例，断言最大并发 writer=1 且每行可解析。
- **状态**：`OPEN`

### CR-M5-02 [Major] 200 响应 JSON 解析失败/缺 `choices` 时不发任何 LLM 事件

- **依据**：`src/videosummary/summarize/openai_compat.py:401` 原句 `choice = resp.json()["choices"][0]`；该语句在 `_call_llm` 的 transport `try/except` 之外，异常直接冒泡，没有 `_emit_llm`；设计 `docs/DESIGN.md:386` 原句“每次 LLM 请求结束发一条（成功 / 将重试 / 放弃各一条）”。
- **观察**：`transport` 返回 200 + 非法 JSON（或 `choices` 缺失）时：

  ```text
  exc_type=JSONDecodeError
  events=[]
  ```

  请求已发生，但 events.log 没有该请求的 `ok/retry/giveup` 行；`run.json`/`job.json` 只有最终 error。JSONDecodeError 的 `str()` 不含 body（本次未泄漏），但事件缺失。
- **影响**：M5 的“每次请求都有调用级事件”不成立；真实 LLM 返回异常 200（网关错误页、截断 JSON）时仍只能靠 error 字符串排查；A2 未覆盖。
- **请求动作**：捕获 `resp.json()`/`choices`/`message` 的解析异常，发 `giveup` 事件并带受控 `error_kind`（需补 `invalid_response` 或归入 transport）；错误文本保持脱敏；补非法 JSON/缺 choices 用例。
- **状态**：`OPEN`

## 2. Minor

### CR-M5-03 [Minor] A2 只测 `map_workers=1`，未覆盖 EventSink 并发写

- **依据**：`tests/test_events.py:168-189` 的 `_summarizer` 默认 `map_workers=1`；`test_default_path_auto_wiring`（`:196-214`）虽走默认 map_workers=4，但没有检查 writer 并发/行完整性。
- **影响**：CR-M5-01 被测试盲区掩盖；93 个测试全绿仍不能证明并发 events.log 正确。
- **请求动作**：增加 `map_workers=4` + 慢 writer 的并发用例，断言 EventSink 串行 writer、events 行可解析且 seq 单调。
- **状态**：`OPEN`（Minor）

### CR-M5-04 [Minor] A2/A4 未覆盖 200 非法 JSON / 缺 choices

- **依据**：`tests/test_events.py` 的 FakeTransport 只返回合法 JSON 或 4xx/5xx/429；没有 200 非法 body、缺 `choices`、缺 `message` 的用例。
- **影响**：CR-M5-02 这类“请求已发生但无事件”的路径没有被验收。
- **请求动作**：补 malformed 200/缺字段用例，断言 `giveup` 事件存在、error_kind 合法、无响应体。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- EventSink 唯一出口、`v/ts/run_id/seq` schema、run_id 区分执行、LLM 行 `event_type="llm"`/`stage="summarizing"`、reduce、failed 终态、seq 单调，均已实现并通过 93 测试。
- 默认 summarizer 自动注入 event_hook；`llm_transport`/`llm_sleep_fn` 默认路径用例通过。
- transport + sleep_fn 走生产重试；429 Retry-After（秒/HTTP-date/无头）与 timeout 分类通过。
- 4xx 脱敏哨兵用例通过；run.json 失败 status/failed_stage/error 通过。
- 日志旁路、event_hook 异常、半行容错、timeout 120 均有测试。
- M1–M4 79 用例回归通过；compileall 通过。

## 4. 结论与下一动作

- 阻断项：Major 2（CR-M5-01/02），Minor 2（CR-M5-03/04）。
- 结论：**M5 Gate C R1 不通过**；不得进入 M5 Gate A。
- 下一动作：
  1. 修 EventSink 写锁（writer 在锁内/队列化）；
  2. 捕获 200 解析/shape 异常并补 `giveup` 事件与 `error_kind`；
  3. 补并发 writer、malformed 200 用例；
  4. 提交 `M5-C1-code-response.md`，进入 **M5-C2**。
- 若 M5-C3 仍不通过：按流程输出分歧摘要。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-C1 | 2026-12-07 | `c433cba` / v1.15 | 不通过 | 2（CR-M5-01/02） | 修复后 M5-C2 |
