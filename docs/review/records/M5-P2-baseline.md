# M5-P2 设计/验收复审基线（DESIGN v1.18 + M5-A2）

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应提交：`1ca7d9a`（v1.18 代码/设计）+ `ed88072`（A2 证据/响应）
> 设计基线：`docs/DESIGN.md` v1.18 @ `sha256:00176d255254c51668f0baa78b6813bfcfb787db3048676b27524bf294ea3030`
> 轮次：**M5-P2**（M5-P1 复审）

## 1. 变更范围

```text
docs/DESIGN.md
src/videosummary/summarize/openai_compat.py
tests/test_events.py
docs/review/records/evidence/m5/{M5-A1-evidence.STATUS.md,M5-A2-evidence.md,a2-*}
docs/review/records/M5-P1-design-response.md
```

- v1.18：timeout 递增封顶、read 超时语义、A1 历史标注、A2 真实重验。
- 代码 `1ca7d9a`；A2 证据 `ed88072`；102 测试。

## 2. 评审范围

- `_attempt_timeout`（`openai_compat.py:146-153`）与最坏总等待公式。
- `_HttpxTransport` 的 connect/read/write/pool 构造（`:156-174`）。
- `M5-A2-evidence.md`、`a2-phase3-*`、`a2-phase4b-*`、`M5-A1-evidence.STATUS.md`。
- P1-04 的“真实 provider 空内容不可人为触发”的如实记录。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `ed88072`；代码 `1ca7d9a` |
| OS / Python | Windows / 3.14.6 |
| 测试 | 102 用例 |
| A2 真实任务 | 同 M5-A1，B 站 BV139bD6gEa8 |

## 4. 说明

- 本次复审不重开 M5 Gate D R4；目标是对 v1.18 收口材料做最终核对。
- M5-A1 已降级为 v1.16 历史验收；当前行为以 M5-A2 为准。
