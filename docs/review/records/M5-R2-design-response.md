# M5-R2 设计评审逐条响应（设计方）

> 对象：`docs/review/records/M5-R2-design-review.md`（Gate D R2，结论 CHANGES_REQUIRED）
> 设计文档修订：v1.14 → **v1.15**（基线 `sha256:4341a892de591d5d7ebabacca73c97899f6ac3c8f6c1f26f6623f1ad8153c175`）
> 日期：2026-12-07

## R1 复核确认

DR-M5-01~07 全部 CLOSED，设计方确认无异议。

## 逐条响应（R2 新发现）

### DR-M5-08 [Major] 生产路径缺少 event_hook → event_writer 桥接 —— **接受**

- **核对**：属实。`pipeline.py:349` 默认构造 `OpenAICompatSummarizer(cfg.llm, language=language)` 未传 `event_hook`，B 的真实 `v2s resume` 走默认路径不会产生 `event_type="llm"` 行；且 `event_hook`/`event_writer` 签名、由谁把结构化事件写入 writer 均未定义。
- **修改**（§4.1「事件日志契约」、§4.3「LLM 调用级事件」、§6.5A）：
  1. **事件模型**：事件即结构化 dict（§4.1 schema v1 字段）；
  2. **唯一出口 EventSink**：pipeline 内设 EventSink，负责补 `v/ts/run_id/seq`、调 `event_writer(event: dict)` 落盘、把 `detail` 转发给 `on_event`（CLI/SSE 透出，`on_event` 签名与 SSE 契约不变）；
  3. **生产默认路径自动接线**：`run_pipeline` 默认构造 summarizer 时**自动注入 `event_hook`**（连到 EventSink），CLI/Web 零改动获得 LLM 事件；
  4. **生产路径验收缝**：`run_pipeline(..., llm_transport=None, llm_sleep_fn=None)` 仅在默认构造 summarizer 时透传（显式注入 `summarizer` 时忽略）；§6.5A 新增要求——至少一条用例**不显式传 summarizer**，经 `llm_transport=fake` 驱动默认构造路径并断言 events.log 含 `event_type="llm"` 行。

### DR-M5-09 [Minor] event_hook 并发异常/顺序未定义 —— **接受**

- **核对**：属实。map 并发下 hook 被多线程调用，异常纪律与事件顺序未定义。
- **修改**（§4.1/§4.3/§6.5A5）：`event_hook` 与 `event_writer` 的**一切异常在调用处吞掉**（旁路纪律，绝不影响主流程）；hook 须可重入，EventSink 内部加锁；schema 必填字段增加 **`seq`**（同一 `run_id` 内单调递增，从 1 开始），作为并发事件的排序依据；A5 扩展为「writer 写失败或 hook 抛异常 → 主流程不受影响」。

### DR-M5-10 [Minor] 失败终态事件发出路径未写死 —— **接受**

- **核对**：属实。现有 `pipeline.py:379-381` 的 `except` 只 `set_stage(FAILED)`，设计未指定 failed 事件由谁发。
- **修改**（§4.1、§6.5A1）：写死——pipeline 的 `except` 分支在 `set_stage(FAILED)` 后**统一经 EventSink 发 `stage=failed` 事件**（error 用 §4.3 脱敏口径）；成功终态 `done` 同样经 EventSink；A1 明确断言失败任务存在 `failed` 终态行。

## 无争议声明

R2 的 1 Major + 2 Minor 全部接受，无 DISPUTED 条目。修订后版本 v1.15，变更清单见 `docs/DESIGN.md` §0.1，请评审方冻结新基线后进入 M5-R3（最后一轮）。
