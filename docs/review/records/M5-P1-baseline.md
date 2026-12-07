# M5-P1 设计评审基线（DESIGN v1.17 收口修订）

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应设计：`docs/DESIGN.md` v1.17（提交 `5dcff32`）
> 设计基线：`sha256:4104a4ad1216ba7d874a48a44a2ea1fa30141707bf4a0984884fa496b11a8956`
> 性质：M5-A1 已通过后的**收口修订评审**（不重开 M5 Gate D R4）；重点 AR-M5-01 与两条 Gate A Advisory。

## 1. 变更范围

```text
docs/DESIGN.md
src/videosummary/summarize/openai_compat.py
tests/test_events.py
```

- v1.17 变更：持久化错误文本收敛（AR-M5-01）、`empty_content` 可重试 + enum、读超时按 attempt 线性递增。
- 代码与设计同一提交；M5-A1 证据仍基于 `ba9dc6d`/`58b1298`。

## 2. 评审范围

- §4.3 失败/重试/错误脱敏/事件字段（`docs/DESIGN.md:398-406`）。
- 与 M5-A1 证据的兼容性（`M5-A1-evidence.md`）。
- `openai_compat.py` 的 timeout/empty_content/raw error 实现。
- 97 → 101 测试回归。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `5dcff32` |
| OS / Python | Windows / 3.14.6 |
| 测试 | 101 用例 |
| 真实 LLM | 未重跑 v1.17 Gate A |

## 4. 说明

- M5-A1 在 `ba9dc6d` 通过；v1.17 改变 timeout 与空内容行为，需重新确认 A1 证据是否仍适用。
- 本轮只写 `docs/review/**`，不修改设计/代码。
