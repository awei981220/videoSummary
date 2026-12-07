# M5 R2 设计评审基线

> 日期：2026-12-07 ｜ 评审方：DSH 评审 Agent
> 对应设计：`docs/DESIGN.md` v1.14（**当前工作区未提交**）
> 设计基线：`sha256:4341a892de591d5d7ebabacca73c97899f6ac3c8f6c1f26f6623f1ad8153c175`
> 轮次：**M5-R2 / 3**

## 1. 变更范围

```text
git diff -- docs/DESIGN.md   # v1.13 → v1.14，尚未 commit
```

- v1.14 落实 DR-M5-01~07：transport/sleep_fn、版本化 events.log schema + run_id、reduce 事件、错误脱敏、Retry-After HTTP-date、event_writer、半行容错。
- M5 代码/测试：未实现；M1–M4 代码与 79 用例为回归基线。

## 2. 评审范围

- §4.1 events.log schema/event_writer/run_id（`docs/DESIGN.md:277-290`）。
- §4.3 transport/event_hook/LLM 事件/reduce/脱敏（`:358-380`）。
- §6.5A/B 验收（`:582-604`）。
- 只复核 R1 的 4 Major/3 Minor 及修改引入的回归。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `2fe9a3f`（M5-R1 评审提交）；设计 v1.14 工作区 |
| OS / Python | Windows / 3.14.6 |
| M1–M4 | 79 用例 |
| M5 代码 | 未实现 |

## 4. 说明

- 设计 v1.14 仍未提交，基线按工作区哈希冻结；定稿前需设计方提交，避免漂移。
- 本轮不扩展新需求；只评审 R1 闭合与修改引入的回归。
