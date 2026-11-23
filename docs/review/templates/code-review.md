# R<n> 代码合规评审报告（Gate C）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `src/**`、`tests/**`、影响行为的配置 |
| 基线 | 全部文件 `sha256` 见 `R<n>-baseline.md`（若可用补 git commit） |
| 轮次 | R<n> / 3 |
| 日期 | YYYY-MM-DD |
| 评审方 | DSH 评审 Agent |
| 状态 | `DRAFT` / `IN_REVIEW` / `CHANGES_REQUIRED` / `APPROVED` / `AWAITING_HUMAN` |
| 结论 | 通过 / 不通过 |

## 1. 评审范围与方法

- 覆盖的 `D-xx`：
- 执行的命令（必须可复现）：
  - `...`
- 证据目录：`docs/review/records/evidence/...`

## 2. 需求 → 实现追踪矩阵

| D-ID | 要求要点 | 实现位置 | 测试/证据 | 结论 |
|---|---|---|---|---|
| D-04 | 仅 FunASR 本地 | `src/...` |  | 符合 / 部分 / 不符合 / 未覆盖 |
| D-05 | 600s+5s 重叠、信任区合并 |  |  |  |
| D-09 | job.json 状态机、原子更新、续跑 |  |  |  |
| D-10 | 重叠算法 |  |  |  |
| D-07 | 非目标未被引入 |  |  |  |
| … |  |  |  |  |

## 3. 非目标检查（`R-11`）

| 非目标 | 是否出现 | 证据 |
|---|---|---|
| Web 多用户 | 否 / 是 |  |
| GPU 加速 |  |  |
| 说话人分离 |  |  |
| 字幕导出 SRT/VTT |  |  |
| 翻译 |  |  |
| 云 ASR |  |  |
| 任务多并发 |  |  |

## 4. 发现（Findings）

### CR-<nn> [Blocker / Major / Minor / Advisory] <一句话标题>

- **依据**：`D-xx` / `R-xx` + 原文位置与原句。
- **观察**：代码位置（`文件:行`）+ 实际行为；复现命令与输出放在 `docs/review/records/evidence/`。
- **影响**：对需求/主路径/验收的具体影响。
- **请求动作**：编码方需要修什么、补什么测试/证据（不代写代码）。
- **状态**：`OPEN` / `CLOSED` / `DISPUTED` / `WAIVED_BY_HUMAN`。

（按同样结构重复。）

## 5. 验收影响（Gate A 预检）

- 里程碑 `<Mx>` 的验收标准是否已有证据：
- 缺失的证据：
- 是否登记为 `AC-xx` Blocker：

## 6. 结论与下一动作

- 阻断项统计：Blocker `<n>`，Major `<n>`，Minor `<n>`，Advisory `<n>`。
- 结论：`APPROVED` / `CHANGES_REQUIRED`。
- 若 `CHANGES_REQUIRED`：编码方提交 `R<n>-code-response.md` + 修改 + 验证输出；下一轮 `R<n+1>`。
- 若已到 R3 且仍不通过：按 `R-06`/`R-07` 输出 `DIVERGENCE-code-<YYYYMMDD>.md`，状态 `AWAITING_HUMAN`。

## 7. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| R1 |  |  |  |  |  |
