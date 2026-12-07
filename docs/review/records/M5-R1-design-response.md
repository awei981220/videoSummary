# M5-R1 设计评审逐条响应（设计方）

> 对象：`docs/review/records/M5-R1-design-review.md`（Gate D R1，结论 CHANGES_REQUIRED）
> 设计文档修订：v1.13 → **v1.14**（基线 `sha256:d3715e0f522e478169fac3e20ded71fdefd0c9bc8d8485f4d2cff6239e6204c6`）
> 日期：2026-12-07

## 逐条响应

### DR-M5-01 [Major] A2/A3 注入缝无法走生产重试路径 —— **接受**

- **核对**：属实。`openai_compat.py` 的 `chat_fn` 是 `prompt -> str` 纯逻辑缝，被 `_map` 直接调用，不进入 `_http_chat` 的重试循环；429/Retry-After 无法由 `str` 返回值表达。
- **修改**（§4.3「LLM 调用级事件」、§6.5A）：注入层级改为 **`transport`（HTTP 层，返回 status/headers/json/text）+ `sleep_fn`**；重试循环留在生产代码，fake transport 返回 429/5xx/超时即走生产重试路径；`chat_fn` 明确保留为**无重试纯逻辑缝**（仅用于六段式/模板等逻辑验收，不进重试循环）。

### DR-M5-02 [Major] events.log schema 撑不起可观测目标 —— **接受**

- **核对**：属实。v1.13 的 `{"ts","stage","detail"}` 把 LLM 结构化字段压进 `detail` 文本，无 `run_id` 区分 run/resume 边界，B 的「哪次执行、哪片、几次、多久」无法稳定回答。
- **修改**（§4.1「事件日志契约」、§6.5A1/B）：改为**版本化 schema（v=1）**：必填 `{v, ts, run_id, event_type, stage}`；`run_id` 每次 run/resume 执行生成（与 job_id 同式）；LLM 字段（`kind/slice_index/slice_count/attempt/result/elapsed_s/wait_s/error_kind`）为**顶层结构化字段**；`detail` 仅为人类可读文本，解析方不得依赖其文案。

### DR-M5-03 [Major] 未覆盖 reduce 调用 —— **接受**

- **核对**：属实。reduce 也是一次 LLM 请求（§4.3「reduce 不缓存」），v1.13 事件只按片建模，reduce 超时会退回到「只有 error 字符串」。
- **修改**（§4.3、§6.5A2/B）：事件增加 **`kind: map|reduce`**；`kind=reduce` 时 `slice_index/slice_count` 为 null；失败定位区分「片 i/N」（map）与「reduce 阶段」；验收补 reduce 事件与 reduce 失败用例。

### DR-M5-04 [Major] 响应体可能进入 events.log/run.json —— **接受**

- **核对**：属实。现有 4xx 异常含 `resp.text[:200]`，按「每个 on_event 均落盘」会进入 events.log，`run.json.error` 同样继承，违反 v1.13 自己写的「不含响应体」。
- **修改**（§4.3「失败与重试语义」新增「错误脱敏口径」、§6.5A4）：**所有持久化产物（job.json.error / run.json.error / events.log）的错误文本只含状态码 + 错误类型 + 失败定位，一律不含响应体**；原 4xx 的 `resp.text` 截断随本版从异常消息中移除（统一口径，不做「终端可见、落盘剥离」的双形态，避免两处漂移）；排障以事件日志的 `error_kind`/状态码为准。验收补「4xx 响应体含哨兵 → 三类产物全文无哨兵」用例。

### DR-M5-05 [Minor] Retry-After 仅秒数 / elapsed_s 未定义 —— **接受**

- **修改**（§4.3、§6.5A3）：`Retry-After` 支持**秒数与 HTTP-date** 两种形式（RFC 9110），解析失败或已过期回退指数退避，封顶 60s；`elapsed_s` 定义为**单次请求耗时**（发出至响应/异常，不含退避等待），退避秒数单列 `wait_s`（仅 `result=retry` 时有意义）。

### DR-M5-06 [Minor] A5/A3 注入无设计级 seam —— **接受**

- **修改**（§4.1 事件日志契约、§4.3）：定义 **`run_pipeline(..., event_writer=None)`**（默认追加写 events.log，测试注入失败 writer 验证旁路纪律）与 summarizer 构造参数 **`sleep_fn`**（默认 `time.sleep`，验收注入记录等待）；均与 M1–M4 注入纪律一致，禁止 monkeypatch。

### DR-M5-07 [Minor] 崩溃半行容错未定义 —— **接受**

- **修改**（§4.1、§6.5A6）：写入方**每行一次追加写**（尽力保证单行原子性）；读取方须**跳过任何不可解析行**（含末尾半行），不得因此失败；验收补末尾半行容错用例。

## 无争议声明

本轮 4 Major + 3 Minor 全部接受，无 DISPUTED 条目。修订后版本 v1.14，变更清单见 `docs/DESIGN.md` §0.1，请评审方冻结新基线后进入 M5-R2。
