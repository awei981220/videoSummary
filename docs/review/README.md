# videoSummary 评审区（Review）

> **仓库级协作契约：** [`AGENTS.md`](../../AGENTS.md)（所有 Agent 的强制入口）
> 入口：先读 [`REVIEW_PROCESS.md`](REVIEW_PROCESS.md)；需求条目查 [`REQUIREMENTS.md`](REQUIREMENTS.md)。

## 当前状态（2026-11-23）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| Gate D 设计/需求 | R2 / 3 | **通过（带条件）** | Minor 1（DR-09 文字澄清） | [`R2-design-review.md`](records/R2-design-review.md) |
| Gate C 代码合规 | R2 / 3 | **不通过** | Major 3（CR-11/12/13）；Minor 1（CR-14） | [`R2-code-review.md`](records/R2-code-review.md) |
| Gate A 验收 | 未启动 | — | 预检 Blocker 1（AC-01） | 见 R2 代码报告 §5 |

基线：[`R2-baseline.md`](records/R2-baseline.md)（34 个文件 SHA-256）。R1 报告与基线保留为历史。复现证据：[`records/evidence/`](records/evidence/)。

## 下一动作

1. **设计方**：把 DR-09 的两点（规则 4 优先于规则 5；sidecar `audio_duration` = 块自身时长）写入 `docs/DESIGN.md` v1.2，与 R3 一起提交。
2. **编码方**：提交 `records/R2-code-response.md`，逐条响应 CR-11–CR-14；重点修“级联失效真正使 ASR 缓存失效”“sidecar 校验块自身音频”“损坏 audio.wav 重归一化”，并补 AC-01 的 M1 fixture/真实视频证据，进入 R3。
3. **人工**：当前无需裁定；只有 R3 仍不通过时，才需要处理《分歧摘要》。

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
