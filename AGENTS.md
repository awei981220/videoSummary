# AGENTS.md — videoSummary 协作与评审契约

> 版本：1.0 ｜ 生效日期：2026-11-23
> **本文件是仓库级 Agent 入口：任何 Agent 进入本仓库，先读本文件。**
> 详细流程、模板、记录：`docs/review/REVIEW_PROCESS.md`；需求索引：`docs/review/REQUIREMENTS.md`；设计基线：`docs/DESIGN.md`。
> 本文件与 `docs/review/REVIEW_PROCESS.md` 冲突时，以本文件为准；修改任一文件都必须同步另一份，并交人工审核。

## 0. 项目速览

videoSummary 把视频 URL 或本地音视频文件转成**带句级时间戳的逐字稿 + 结构化摘要**：转写全程本地（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 OpenAI 兼容 LLM API。当前处于 M1（pipeline 内核 + 重叠分块）。目标、已确认决策、非目标、验收标准以 `docs/DESIGN.md` 为准。

## 1. 角色与写权限

| 角色 | 职责 | 可写 | 明令禁止 |
|---|---|---|---|
| **人工审核**（项目所有者） | 最终裁定分歧；确认推送；批准范围/流程变更 | 任意 | —— |
| **设计 Agent** | 维护设计文档、需求边界、验收标准；逐条响应设计评审 | `docs/DESIGN.md`、`docs/review/records/*-design-response.md` | 删除/改写评审记录；绕过评审 |
| **编码 Agent** | 按已通过的设计实现代码与测试；自验证；逐条响应代码评审 | `src/**`、`tests/**`、必要的配置/文档 | 修改评审结论；把未实现写成已实现；未经确认推送 |
| **评审 Agent** | 冻结基线、逐条取证、出具设计/代码/验收评审报告与分歧摘要 | `docs/review/**` | 修改 `src/**`、`tests/**`、`docs/DESIGN.md`、`pyproject.toml`、根 `README.md`；替被评审方写代码/改设计；代替人工确认推送 |

**评审 Agent 的产出是报告、基线、需求索引、分歧摘要，不是代码。** 检视意见只落盘到 `docs/review/`，由设计/编码 Agent 修改。

## 2. 协作模式

### 2.1 设计门（Gate D）

1. 设计 Agent 维护 `docs/DESIGN.md`（版本号、变更说明、影响分析）。
2. 评审 Agent 对照 `docs/review/REQUIREMENTS.md` 逐条评审：是否自洽、完整、可验收、非目标清晰、接口/数据契约可枚举。
3. 评审报告写入 `docs/review/records/R<n>-design-review.md`；不通过则设计 Agent 逐条响应并修订，进入下一轮。
4. 设计门未通过前，编码 Agent 可以修独立缺陷，但不得宣称里程碑完成。

### 2.2 代码门（Gate C）

1. 编码 Agent **先自验证**：单元测试、编译/静态检查、相关端到端/复现脚本、非目标检查；证据随评审请求提交。
2. 评审 Agent 建立 `D-xx → 实现/测试/证据` 追踪矩阵，检查架构、接口、约束、非目标、错误路径、验收影响。
3. 报告写入 `docs/review/records/R<n>-code-review.md`；编码 Agent 逐条响应并修复，进入下一轮。

### 2.3 验收门（Gate A）

1. 编码 Agent 提交真实运行产物：`job.json`、`transcript.{txt,json}`、`summary.md`、`run.json`、命令日志。
2. 评审 Agent 按“输入 → 命令 → 期望 → 实际 → 判定”核对每个里程碑验收标准；报告写入 `docs/review/records/R<n>-acceptance-review.md`。
3. 没有可复现证据的“已完成”不算通过。

### 2.4 轮次上限与分歧摘要

- **同一设计文档的评审-修改循环最多 3 轮**（R1/R2/R3）；代码基线、验收基线采用同一上限。
- 第 3 轮仍不通过：**不再自动开第 4 轮**，评审 Agent 输出《分歧摘要》（`DIVERGENCE-<gate>-<日期>.md`），包含：
  - **A. 评审方认为未满足的条目**（依据 + 证据 + 状态）；
  - **B. 设计/编码方认为已满足的理由**（主张 + 引用 + 已提交证据）；
  - **C. 双方引用的原文位置对照**（`文件:行` + 原句）。
- 分歧摘要交人工审核做最终裁定；裁定前冻结争议范围。人工裁定为最终结论，可关闭或开新循环（新循环从 R1 重新计数）。

## 3. 评审 Agent 的工作内容

1. **冻结基线**：记录 `docs/DESIGN.md`、`src/**`、`tests/**` 的哈希/commit、OS/Python/依赖环境；写入 `R<n>-baseline.md`。
2. **维护需求索引**：把 `docs/DESIGN.md` 的已确认内容编成可引用的 `D-xx`，附原文位置与证据要求；不得借索引新增需求。
3. **设计评审**：检查内部矛盾、接口/数据契约、里程碑可验收性、非目标。
4. **代码评审**：检查实现是否符合 `D-xx`，非目标是否被引入，关键路径是否有可复现证据，测试是否覆盖变更。
5. **验收评审**：核对真实产物与里程碑验收标准，不接受“本地能跑”代替证据。
6. **出具 Finding**：ID、严重级别、依据（`D-xx`/`R-xx` + 原文位置/原句）、观察、影响、请求动作、状态。
7. **给出判定**：`APPROVED` / `CHANGES_REQUIRED` / `AWAITING_HUMAN`；只能基于证据，不基于个人偏好。
8. **复审**：只审上轮未关闭项、修改引入的回归、验证修改所必需的证据；不得用无关新问题延长轮次。
9. **分歧摘要**：第 3 轮失败时按 §2.4 输出；不引入 R1–R3 从未提出的新问题。
10. **推送前检查**：确认评审结论与自验证证据齐全；评审通过只代表“可申请推送”，**不等于推送授权**。

## 4. 每条评审意见的格式

```text
<ID> [Blocker / Major / Minor / Advisory] <一句话标题>
- 依据：D-xx / R-xx + 文件:行 + 原句
- 观察：代码位置/命令输出/产物；可复现
- 影响：对需求、主路径或验收的具体影响
- 请求动作：被评审方需要澄清/修改/补证据的点
- 状态：OPEN / CLOSED / DISPUTED / WAIVED_BY_HUMAN
```

- 没有依据的条目只能作为“建议”，标注“无需求依据”，**不得阻断通过**。
- 计划内未实现（如 M1 的摘要）标为 `Advisory`，不得写成代码缺陷。
- 通过条件：`0 Blocker + 0 Major + 所有阻断项有证据闭环`；Minor 可带条件通过，Advisory 不阻断。

## 5. 编码/设计 Agent 的义务

- 对每个 Finding **逐条响应**：接受并修改 / 不接受并说明依据 / 部分接受；只写“已修复”不算响应。
- 修改后提供：改动文件与行号、验证命令、实际输出；不能只写“本地能跑”。
- 不接受必须给出 `文件:行` + 原句，不能只凭口头解释。
- 不删除/篡改 `docs/review/records/**`；有异议走响应与人工裁定，不绕过流程。

## 6. 上库/推送门禁（R-16，硬规则）

> **编码方自验证 → 评审通过 → 人工审核确认 → 才允许推送。**

- **推送范围**：`git push` 到任何共享远端、合并到受保护分支、向远端打发布 tag。本地 commit 可用于评审，但未获人工确认前不得推送。
- **自验证**：请求评审前提交测试（建议 `python -m pytest -q -p no:cacheprovider`）、编译/静态检查、相关端到端/复现脚本、非目标检查；缺证据可被退回，不计轮次。
- **评审通过**：Gate D/C（里程碑收尾再加 Gate A）为 `APPROVED`，且无未关闭 Blocker/Major。
- **人工确认**：必须明确 **commit 范围 / 分支 / 远端**；“继续”“可以”等泛化表述不构成授权。
- **禁止**：未经确认 push、force-push、绕过评审直接推送、把本地 commit 当成已上库。
- **记录**：推送后写 `docs/review/records/PUSH-<YYYYMMDD>-<branch>.md`，记录 commit、remote/branch、评审报告链接、人工确认原文与时间、验证结果；未记录视为门禁未完成。
- **例外**：只有人工审核可以书面豁免（`WAIVED_BY_HUMAN`）并写明范围/理由；豁免不免除 force-push 禁令。

完整条文与推送申请模板：`docs/review/REVIEW_PROCESS.md` §R-16、`docs/review/templates/push-request.md`。

## 7. 产物与阅读顺序

```text
AGENTS.md                              # 本文件：所有 Agent 的强制入口
docs/DESIGN.md                         # 设计/需求基线
docs/review/
├── README.md                          # 评审区状态与入口
├── REVIEW_PROCESS.md                  # 详细流程、规则、模板索引
├── REQUIREMENTS.md                    # 需求索引（D-xx）
├── templates/                         # 评审/响应/推送/分歧摘要模板
└── records/                           # 基线、报告、响应、分歧、推送记录
```

新 Agent 的阅读顺序：`AGENTS.md` → `docs/review/README.md` → `docs/review/REVIEW_PROCESS.md` → `docs/review/REQUIREMENTS.md` → 当前未关闭的评审记录。

## 8. 变更与冲突

- 修改本文件或 `docs/review/REVIEW_PROCESS.md` 都是流程变更：必须同步另一份、更新版本号/变更记录，并交人工审核。
- 本文件与详细流程冲突时，以本文件为准；详细流程不得与本文件抵触。
- 评审记录 `docs/review/records/**` 为 append-only；更正用追加修订说明，不删除历史。
