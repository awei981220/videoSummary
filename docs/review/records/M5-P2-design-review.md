# M5-P2 设计/验收复审报告（v1.18 + M5-A2）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | v1.18 timeout 封顶/read 语义 + M5-A2 真实重验 + P1-04 如实记录 |
| 基线 | `M5-P2-baseline.md`；设计 v1.18 `00176d…`；代码 `1ca7d9a`；证据 `ed88072` |
| 轮次 | **M5-P2** |
| 日期 | 2026-12-07 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（2 Minor + 1 Advisory） |
| 结论 | **通过**：封顶语义/A2 证据成立；M5 收口 |

## 1. P1 发现复核

| Finding | 状态 | 复核依据 | 说明 |
|---|---|---|---|
| P1-01 A1 证据失效 | `CLOSED` | `M5-A1-evidence.STATUS.md`、`M5-A2-evidence.md` | A1 降级为 v1.16 历史；A2 重跑 v1.18 phase3/4b。 |
| P1-02 timeout 无上限 | `CLOSED` | `openai_compat.py:146-153`、`:404`；`test_timeout_escalates_capped`/`cap_scales_with_base` | `_attempt_timeout=min(base*n,2base)`；base=1 → 1/2/2/2；默认 120 最坏 ≈847s；A2 elapsed 1.43/2.29/2.28/2.26 符合。 |
| P1-03 read vs overall | `CLOSED`（有 1 Minor） | `_HttpxTransport` `:165-171`；设计 `:408` | 使用 `httpx.Timeout(read=t,...)`，read 递增；但 connect/write/pool 用 `min(t,30)` 而非设计“固定30s”。 |
| P1-04 空内容真实证据 | **接受如实记录** | `M5-A2-evidence.md:31-34` | A2 窗口空内容 0 条；自动测试覆盖 retry/耗尽；A1 4a/4b 为 v1.16 历史样本。未虚构真实证据，符合条件式记录。 |

## 2. M5-A2 证据

- A2 phase3：run `20261207-142348-ad62`，10 行；超时 1.43/2.29/2.28/2.26s（1/2/2/2），retry×3 + giveup；`run.json.error` 不含底层原文；giveup detail 含原文；failed。
- A2 phase4b：run `20261207-142421-222d`，9 行；map 57.2s + reduce 41.8s → done；7 partials + summary.md。
- A2 final：**69 行 / 8 个 run_id / 18 LLM 事件**（map+reduce），每 run seq 单调；A1 6 + A2 2。
- empty_content 实际 0 条；A2 文档如实标注 provider 随机、不可人为触发。
- A1 状态已 append-only 标注，未篡改原证据。

## 3. Minor / Advisory

### M5-P2-01 [Minor] `_HttpxTransport` 的 connect/write/pool 不是设计写的“固定 30s”

- **依据**：`docs/DESIGN.md:408` 原句“connect/write/pool 固定 30s”；`openai_compat.py:170-171` 原句 `connect=min(t, 30.0)`、`write=min(t,30.0)`、`pool=min(t,30.0)`。
- **观察**：`t=1` 时 connect/write/pool 实际为 1s，不是 30s；`timeout_seconds=1` 的 A2 phase3 即此场景。功能不受影响（read 仍是 1/2/2/2），但设计/代码语义不一致。
- **请求动作**：改为固定 `30.0`（read 仍 t），或把设计改为 `min(t,30)`；补构造断言。不阻断 M5。
- **状态**：`OPEN`（Minor）

### M5-P2-02 [Minor] A2 文档称 80 行，实际 `a2-final-events.log` 为 69 行

- **依据**：`M5-A2-evidence.md:40` 原句“80 行 / 8 个 run”；实际 `a2-final-events.log` **69 行**（A1 50 + A2 19），8 个 run_id、18 个 LLM 事件。
- **观察**：run 数/seq/schema 均正确，仅行数统计偏差 11；不影响证据结论。
- **请求动作**：更正为 69 行；或在文档中说明统计口径（若包含其他文件）。
- **状态**：`OPEN`（Minor）

### M5-P2-03 [Advisory] 空内容路径仍无 v1.18 真实样本

- **依据**：`M5-A2-evidence.md:31-34`；`a2-final-events.log` empty_content 0。
- **观察**：自动化覆盖重试/耗尽，A1 4a/4b 是 v1.16 真实样本；v1.18 尚未在真实 provider 复现。记录如实，不虚构；接受为已知限制。
- **处理**：后续真实复现时留痕；**不阻断 M5**。
- **状态**：`OPEN`（Advisory）

## 4. 测试

```text
pytest: 102 passed
unittest: 102 OK
compileall: 通过
```

M1–M4 的 79 个历史用例包含在内。

## 5. 结论

- 阻断项：Blocker 0，Major 0，Minor 2（P2-01/02），Advisory 1（P2-03）。
- 结论：**M5-P2 通过**；M5-A2 真实重验成立，M5 收口。
- M5 设计 v1.18 / 代码 `1ca7d9a` / A2 证据 `ed88072`；A1 为 v1.16 历史验收。
- 后续维护：P2-01 固定 30s 语义、P2-02 行数更正；不影响 M5 完成。

## 6. 记录

| 项 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M5-P1 | 2026-12-07 | v1.17 | 不通过 | 2 | v1.18 + A2 |
| M5-P2 | 2026-12-07 | v1.18 `00176d…` | **通过（2 Minor + 1 Advisory）** | 0 | M5 收口 |
