# videoSummary 评审区（Review）

> **仓库级协作契约：** [`AGENTS.md`](../../AGENTS.md)（所有 Agent 的强制入口）
> 入口：先读 [`REVIEW_PROCESS.md`](REVIEW_PROCESS.md)；需求条目查 [`REQUIREMENTS.md`](REQUIREMENTS.md)。

## 当前状态（2026-11-23）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| Gate D 设计/需求 | R3 / 3 | **通过** | 无 | [`R3-design-review.md`](records/R3-design-review.md) |
| Gate C 代码合规 | R3 / 3 | **通过** | 无 | [`R3-code-review.md`](records/R3-code-review.md) |
| Gate A 验收 | R2 / 3 | **通过** | 无 | [`R2-acceptance-review.md`](records/R2-acceptance-review.md) |

基线：[`R3-baseline.md`](records/R3-baseline.md)（38 个文件 SHA-256）；验收基线 [`R2-acceptance-baseline.md`](records/R2-acceptance-baseline.md)。AC-01 证据：[`records/evidence/m1/`](records/evidence/m1/)。

## M5 状态（2026-12-07）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| M5 Gate D 设计/需求 | M5-R3 / 3 | **通过（带 1 个 Minor 条件）** | DR-M5-11 留 Gate C | [`M5-R3-design-review.md`](records/M5-R3-design-review.md) |
| M5 Gate C 代码合规 | M5-C2 / 3 | **通过（带 2 个 Minor 条件）** | CR-M5-05/06 留 Gate A/文档同步 | [`M5-C2-code-review.md`](records/M5-C2-code-review.md) |
| M5 Gate A 验收 | M5-A1 / 3 | **通过（历史基线）** | A1 为 v1.16；当前行为由 A2/P2 重验 | [`M5-A1-acceptance-review.md`](records/M5-A1-acceptance-review.md) |
| M5 收口修订评审 | M5-P2 | **通过（2 Minor + 1 Advisory）** | 0 Major；P2-01/02 后续 | [`M5-P2-design-review.md`](records/M5-P2-design-review.md) |

基线：[`M5-P2-baseline.md`](records/M5-P2-baseline.md)。**M5 已完成并收口**（设计 v1.18 / 代码 `1ca7d9a` / A2 证据 `ed88072`）。M5-A1 为 v1.16 历史验收，A2 为当前行为。

后续维护：P2-01 `_HttpxTransport` connect/write/pool 固定 30s 语义、P2-02 A2 行数更正；P2-03 空内容无 v1.18 真实样本（如实记录）。均不阻断 M5。

**M1–M5 全部完成**；后续为发布/维护。

## M4 状态（2026-11-24，已收口）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| M4 Gate D 设计/需求 | M4-R2 / 3 | **通过** | 无 | [`M4-R2-design-review.md`](records/M4-R2-design-review.md) |
| M4 Gate C 代码合规 | M4-C2 / 3 | **通过** | 0 Blocker/Major | [`M4-C2-code-review.md`](records/M4-C2-code-review.md) |
| M4 Gate A 验收 | M4-A3 / 3 | **通过** | 0 Blocker/Major；1 Advisory | [`M4-A3-acceptance-review.md`](records/M4-A3-acceptance-review.md) |

基线：[`M4-A3-baseline.md`](records/M4-A3-baseline.md)。**M4 已完成并收口**（设计 v1.12 / 代码 `6c84613`/`231cbe5` / 证据 `78460d1`）。

Advisory：`14-a3-segmenting.png` 的列表/详情滞后帧；segmenting 权威证据为 `gate-a2-sse-stream.log`。

**里程碑状态**：M1/M2/M3/M4 均已完成。后续为发布/维护，不再新增里程碑门禁。

## M3 状态（2026-11-24，已收口）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| M3 Gate D 设计/需求 | M3-R3 / 3 | **通过** | 无 | [`M3-R3-design-review.md`](records/M3-R3-design-review.md) |
| M3 Gate C 代码合规 | M3-C2 / 3 | **通过** | 0 Blocker/Major | [`M3-C2-code-review.md`](records/M3-C2-code-review.md) |
| M3 Gate A 验收 | M3-A1 / 3 | **通过（Windows 范围）** | 0 Blocker/Major；2 Advisory | [`M3-A1-acceptance-review.md`](records/M3-A1-acceptance-review.md) |

基线：[`M3-A1-baseline.md`](records/M3-A1-baseline.md)。**M3 已完成并收口**（设计 v1.10 / 代码 `f7feafa` / 证据 `e527761`）。

2 条 Advisory 留 M4/发布前：macOS `S_IXUSR` + 真实 `--fix` 实测；真实短视频补充场景②的内容路径。

**下一里程碑**：M4（`v2s serve` + SSE + 无构建 Web 页）。

## M2 状态（2026-11-23）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| M2 Gate D 设计/需求 | M2-R3 / 3 | **通过** | 无 | [`M2-R3-design-review.md`](records/M2-R3-design-review.md) |
| M2 Gate C 代码合规 | M2-C1 / 3 | **通过（带 5 个 Minor 条件）** | CR-M2-01–05 已闭合/转 M3 | [`M2-C1-code-review.md`](records/M2-C1-code-review.md) |
| M2 Gate A 验收 | M2-A1 / 3 | **通过** | 2 个 Minor 留 M3 | [`M2-A1-acceptance-review.md`](records/M2-A1-acceptance-review.md) |

基线：[`M2-C1-baseline.md`](records/M2-C1-baseline.md)、[`M2-A1-baseline.md`](records/M2-A1-baseline.md)。**M2 验收完成**，M1 已交付并推送。

**M2 下一动作**：进入 M3 准备。M3 需处理：`prompts/` 纳入 package data、用 `v2s` 入口复跑一次 M2 B、修正 `AC-02-real-llm.md` 的版本引用；M2 不因此重开门禁。

## 交付状态

- **M1 设计与代码终评通过，验收通过。**
- **已推送**：`3a16568..a54adfe` → `origin/main`（14 个提交，2026-11-23）。记录见 [`PUSH-20261123-main.md`](records/PUSH-20261123-main.md)。
- 推送记录文件本身是推送后的留档提交，不在已推送范围；如需同步到远端，按 R-16 单独确认。
- 下一步：M2 需求/设计；任何后续推送仍需 R-16 人工确认。

> 操作权限（2026-11-23）：`docs/review/**`、`src/**`、`tests/**` 在 `workspace-write` 下已可写；评审与工作区内沙盒测试不再为这些操作请求完全权限。DSH 的审批是**一次性**的，没有 per-path / per-command 的“永久放行”白名单；只有写工作区外、改 ACL、装系统依赖等真正越界的操作才仍可能请求审批。
>
> 测试命令建议：`$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider`。带 `-p no:cacheprovider` 可避开 DSH 根目录“禁止删除子项”策略留下的不可读 pytest 临时目录。

## 硬规则速记

- 同一设计文档的评审-修改循环**最多 3 轮**；第 3 轮仍不通过，**不再自动循环**，输出《分歧摘要》（A 评审方未满足条目 / B 被评审方已满足理由 / C 双方原文位置），交人工最终裁定。
- **上库/推送门禁（R-16）**：编码方自验证 → 评审通过 → 人工确认具体 commit/分支/远端 → 才允许推送；未确认不得 push、不得 force-push。模板见 [`templates/push-request.md`](templates/push-request.md)。
- 每条结论必须有依据（`D-xx`/`R-xx` + 原文位置/原句 + 可复现证据）；无依据的建议不阻断。
- 评审方不直接改代码/设计文档；检视意见落盘 `docs/review/`，由设计方/编码方修改。

## 目录

```text
docs/review/
├── REVIEW_PROCESS.md        # 评审章程与规则（R-01..R-16）
├── REQUIREMENTS.md          # 需求基线索引（D-01..D-17）
├── README.md                # 本页：状态与入口
├── templates/               # 设计/代码/验收/响应/推送申请/分歧摘要模板
└── records/
    ├── R1-baseline.md
    ├── R1-design-review.md
    ├── R1-code-review.md
    └── evidence/            # 可复现脚本与产物
```
