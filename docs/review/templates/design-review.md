# R<n> 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` |
| 基线 | `sha256:<hash>`（`R<n>-baseline.md`） |
| 轮次 | R<n> / 3 |
| 日期 | YYYY-MM-DD |
| 评审方 | DSH 评审 Agent |
| 状态 | `DRAFT` / `IN_REVIEW` / `CHANGES_REQUIRED` / `APPROVED` / `AWAITING_HUMAN` |
| 结论 | 通过 / 不通过 |

## 1. 评审范围与方法

- 本轮覆盖的 `D-xx`：
- 使用的规则：`R-01`…`R-15`
- 取证方式：读原文、交叉核对章节、对照代码/结构、检查验收标准可复现性。

## 2. 逐条判定

| D-ID | 结论（符合 / 不符合 / 歧义 / 未覆盖） | 依据（原文位置 + 原句） | 说明 |
|---|---|---|---|
| D-01 |  |  |  |
| … |  |  |  |

> “歧义”不是“不符合”。歧义条目必须写清：两种以上解释分别是什么、各自会导致什么实现差异、需要谁裁定。

## 3. 发现（Findings）

### DR-<nn> [Blocker / Major / Minor / Advisory] <一句话标题>

- **依据**：`D-xx` / `R-xx` + `docs/DESIGN.md:<行>` 原句“……”。
- **观察**：具体矛盾/缺口是什么；引用相关章节/代码位置。
- **影响**：会导致什么实现分歧、验收不可判定或返工。
- **请求动作**：设计方需要澄清/修订的具体点（不替设计方做决策）。
- **状态**：`OPEN` / `CLOSED` / `DISPUTED` / `WAIVED_BY_HUMAN`。

（按同样结构重复。）

## 4. 结论与下一动作

- 阻断项统计：Blocker `<n>`，Major `<n>`，Minor `<n>`，Advisory `<n>`。
- 结论：`APPROVED` / `CHANGES_REQUIRED`。
- 若 `CHANGES_REQUIRED`：设计方需在 `<日期>` 前提交 `R<n>-design-response.md` 与修订后的 `docs/DESIGN.md`；下一轮为 `R<n+1>`。
- 若已到 R3 且仍不通过：按 `R-06`/`R-07` 输出 `DIVERGENCE-design-<YYYYMMDD>.md`，状态 `AWAITING_HUMAN`，停止自动循环。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| R1 |  |  |  |  |  |
