# videoSummary 评审区（Review）

> **仓库级协作契约：** [`AGENTS.md`](../../AGENTS.md)（所有 Agent 的强制入口）
> 入口：先读 [`REVIEW_PROCESS.md`](REVIEW_PROCESS.md)；需求条目查 [`REQUIREMENTS.md`](REQUIREMENTS.md)。

## 当前状态（2026-11-23）

| 门禁 | 轮次 | 结论 | 阻断项 | 报告 |
|---|---|---|---|---|
| Gate D 设计/需求 | R3 / 3 | **通过** | 无 | [`R3-design-review.md`](records/R3-design-review.md) |
| Gate C 代码合规 | R3 / 3 | **通过** | 无（Gate C） | [`R3-code-review.md`](records/R3-code-review.md) |
| Gate A 验收 | R1 / 3 | **不通过** | Major 1（AR-01：自动化 fixture 缺中断用例）；Minor 2（AR-02/03） | [`R1-acceptance-review.md`](records/R1-acceptance-review.md) |

基线：[`R3-baseline.md`](records/R3-baseline.md)（38 个文件 SHA-256）；验收证据基线 [`R1-acceptance-baseline.md`](records/R1-acceptance-baseline.md)。R1/R2 报告保留为历史。AC-01 证据：[`records/evidence/m1/`](records/evidence/m1/)。

## 下一动作

1. **编码方**：补 `test_e2e_fixture.py` 的“首跑 → 中断 → 续跑 → 参数变化”中断用例；修 AR-02（断言全部块重切）与 AR-03（证据文档命令/过期说明），进入 **Gate A R2**。
2. **评审方**：按 §6.1A/§6.1B 复核；Gate D/C 已关闭，不再开第 4 轮。
3. **推送**：Gate A 通过后按 R-16 提交 `PUSH-REQUEST`，人工确认 commit/分支/远端后才可 push。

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
