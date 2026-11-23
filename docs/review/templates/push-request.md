# 推送申请（PUSH-REQUEST）

> 依据：`docs/review/REVIEW_PROCESS.md` `R-16` 上库/推送门禁
> 提交方：编码方 ｜ 日期：YYYY-MM-DD ｜ 分支：`<branch>` ｜ 远端：`<remote>`

## 1. 拟推送范围

- **commit 范围**：`<base>..<head>`（逐个列出 hash）
- **变更摘要**：
- **影响的 `D-xx` / 模块**：
- **是否包含设计变更**：否 / 是（若是，附 `R-13` 变更说明与评审链接）

## 2. 编码方自验证（请求前完成）

| 验证项 | 命令 | 结果 | 证据位置 |
|---|---|---|---|
| 单元测试 | `$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider` |  |  |
| 编译/静态检查 |  |  |  |
| 端到端/复现脚本 |  |  |  |
| 非目标检查（`R-11`） |  |  |  |
| 基线冻结（哈希/commit） |  |  |  |

> 任何一项缺失，评审方可以退回申请；该退回不计入 `R-05` 的三轮上限。

## 3. 评审状态

| 门禁 | 报告/基线 | 结论 | 未关闭 Blocker/Major |
|---|---|---|---|
| Gate D 设计/需求 | `docs/review/records/R<n>-design-review.md` | `APPROVED` / 不适用 |  |
| Gate C 代码合规 | `docs/review/records/R<n>-code-review.md` | `APPROVED` |  |
| Gate A 验收（里程碑收尾） | `docs/review/records/R<n>-acceptance-review.md` | `APPROVED` / 不适用 |  |

- 评审方结论链接：
- 仍需处理的 Minor（如有）：

## 4. 人工确认（待填，项目所有者填写）

- **确认人**：
- **确认时间**：
- **确认原文**（必须明确 commit 范围 / 分支 / 远端）：
- **允许的操作**：`git push <remote> <branch>` / 合并到 `<protected-branch>` / 推送 tag `<tag>`
- **确认范围外的操作**：不允许
- **结论**：`CONFIRMED` / `REJECTED` / `WAIVED_BY_HUMAN`

## 5. 推送记录（推送后填写）

- **实际推送的 commit**：
- **命令**：
- **remote / branch**：
- **推送时间**：
- **结果**（成功/失败，失败原因）：
- **归档**：`docs/review/records/PUSH-<YYYYMMDD>-<branch>.md`

> 未完成第 4 节确认就执行第 5 节，视为违反 `R-16`；评审方不得代替人工填写第 4 节。
