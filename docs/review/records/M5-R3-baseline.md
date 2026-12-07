# M5 R3 设计评审基线

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应设计：`docs/DESIGN.md` v1.15（**当前工作区未提交**）
> 设计基线：`sha256:ed0e5f669d80d3cfb1f161948584cd6933b5c1ccd4f9280b63dcab35ec6a5f80`
> 轮次：**M5-R3 / 3**（最后一轮）

## 1. 变更范围

```text
git diff -- docs/DESIGN.md   # v1.14 → v1.15，尚未 commit
```

- v1.15 落实 DR-M5-08~10：EventSink、默认 summarizer event_hook 接线、seq、异常旁路、failed 终态。
- M5 代码/测试：未实现；M1–M4 代码与 79 用例为回归基线。

## 2. 评审范围

- §4.1 EventSink/schema/seq/run_id（`docs/DESIGN.md:288-301`）。
- §4.3 event_hook/transport/失败终态（`:380-387`）。
- §6.5A/B 验收（`:595-616`）。
- 只复核 R2 的 1 Major/2 Minor 与修改引入的回归。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `0185641`（M5-R2 评审提交）；设计 v1.15 工作区 |
| OS / Python | Windows / 3.14.6 |
| M1–M4 | 79 用例 |
| M5 代码 | 未实现 |

## 4. 说明

- 设计 v1.15 仍未提交；冻结按工作区哈希，设计方应在进入 Gate C 前提交。
- 本轮为 M5 设计最后一轮；通过则不重开设计门。
