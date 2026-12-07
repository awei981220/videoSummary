# M5 Gate A R1 验收评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M5 §6.5B 真实 LLM 验收证据（4 阶段 / 6 个 run） |
| 基线 | `M5-A1-baseline.md`；设计 v1.16；代码 `ba9dc6d`；证据 `58b1298` |
| 轮次 | **M5-A1 / 3** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（1 个 Minor + 2 个 Advisory） |
| 结论 | **通过**：M5 可观测性/鲁棒性在真实任务上成立；M5 收口 |

## 1. §6.5A 自动化

```text
pytest: 97 passed
unittest: 97 OK
compileall: 通过
```

- M1–M4 的 79 个历史用例包含在内。
- C2 两个条件已闭环：
  - `DESIGN.md` v1.16 增补 `error_kind=invalid_response`；
  - `test_concurrent_map_events_log_integrity` 断言并发 events.log 每行可解析、seq 与行序一致；
  - 97 用例含 `tests/test_events.py` 18 项。

## 2. §6.5B 真实任务三步

| 阶段 | 实际 | 判定 |
|---|---|---|
| ① 全缓存复用 resume | 6 行 stage 事件、0 LLM 事件、done；partials/summary mtime 不变 | ✅ |
| ② 缺第 7 片补算 | 12 行；map 7/7；reduce 连续 3 次 180s timeout 后第 4 次 148.5s 成功；前 6 片 mtime 不变 | ✅ |
| ③ `timeout_seconds=1` 失败 | map 片 6/7：retry×3 + giveup；`stage=failed`；`run.json status=failed`、`failed_stage=summarizing`、error 含片 6/7 | ✅ |
| ④ 恢复补片 | 4a 空内容失败（额外真实 provider 路径）；4b map 66.9s + reduce 34.7s → done | ✅ |

## 3. 横向核对

- `final-events.log` 50 行，6 个 `run_id`；每 run `seq` 从 1 连续、与行序一致。
- `event_type`：38 stage + 12 llm；LLM 7 map + 5 reduce；reduce 的 slice 字段为 null。
- LLM 行 `event_type="llm"`、`stage="summarizing"`；终态 done/failed 均经 EventSink。
- 失败 run.json（阶段 3/4a）均 `status=failed`；最终 run.json/job.json 为 done。
- `api_key`/`Bearer`/`sk-`/响应体在证据目录与产物中未发现实际密钥（`M5-A1-evidence.md` CLEAN；扫描命中仅为说明文字）。
- 用户配置已复原 `timeout_seconds=180`；阶段 3 的临时 1s 未残留。
- 代码版本 `ba9dc6d`；97 测试通过。

## 4. Minor

### AR-M5-01 [Minor] `phase3-run.json` 的 error 包含底层 timeout 原文，超出“状态码+错误类型+定位”口径

- **依据**：`docs/DESIGN.md:389` 原句“所有持久化产物……错误文本只含状态码 + 错误类型 + 失败定位”；`phase3-run.json:4` 原句 `"LLM 请求重试耗尽（片 6/7，3 次，timeout）：The read operation timed out"`。
- **观察**：错误已含片定位/类型，且不含响应体/密钥；但额外带底层异常文本，严格按 v1.16 口径不允许。
- **影响**：无安全泄漏；只是错误持久化口径不一致，可能随 provider 异常文案变化。
- **请求动作**：将 timeout 的持久化 error 收敛为“timeout + 片 6/7 + 次数”，底层原文只进终端/事件 detail；或更新设计允许该文本。不阻断 M5。
- **状态**：`OPEN`（Minor）

## 5. Advisory

- **AR-M5-02**：阶段 4a 的 200-空内容 giveup 无 `error_kind`、不重试；设计允许 `error_kind?` 可选，但严格 enum 解析会漏。建议后续补 `empty_content` 或 1 次重试。
- **AR-M5-03**：阶段 2 的 reduce 连续 3 次打满 180s、阶段 4b 仅 34.7s，provider 延迟方差大；长视频用户建议 `timeout_seconds ≥ 300`，后续可考虑 attempt 递增超时。

## 6. 结论

- 阻断项：Blocker 0，Major 0，Minor 1（AR-M5-01），Advisory 2。
- 结论：**M5 Gate A R1 通过**；M5 验收完成，M5 收口。
- M5 设计 v1.16、代码 `ba9dc6d`、证据 `58b1298` 作为验收基线。
- 无需分歧摘要。

## 7. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-A1 | 2026-12-07 | `58b1298` / v1.16 | **通过（1 Minor）** | 0 | M5 收口，进入发布/维护 |
