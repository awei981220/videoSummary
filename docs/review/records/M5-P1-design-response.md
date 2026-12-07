# M5-P1 设计评审响应（被评审方提交）

> 提交方：设计方/编码方
> 对应评审报告：`M5-P1-design-review.md`（DESIGN v1.17，结论 CHANGES_REQUIRED）
> 修复提交：`1ca7d9a`（DESIGN v1.18 + 代码 + 测试）；A2 证据见 `evidence/m5/M5-A2-evidence.md`
> 日期：2026-12-07

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| DR-M5-P1-01 [Major] v1.17 使 M5-A1 证据失效 | 接受并修改（选「补 M5-A2」分支） | 评审原句「要么回退 v1.17 行为变更，要么补一次 M5-A2」 | ① 新增 `evidence/m5/M5-A1-evidence.STATUS.md`：A1 降级为「v1.16 历史验收」，未受影响项（阶段 1/2 复用边界、schema/run_id/seq/终态、泄漏扫描、失败 run.json）仍然有效；② 新增 `M5-A2-evidence.md` + `a2-phase3-*`/`a2-phase4b-*`：v1.18 代码（`1ca7d9a`）真实重验超时失败与恢复 | 见 M5-A2 证据 §1：A2 阶段 3 elapsed 1.43/2.29/2.28/2.26（封顶递增），阶段 4 done |
| DR-M5-P1-02 [Major] 递增无总上限 | 接受并修改 | 评审请求动作「per_attempt = min(base*n, cap)」 | ① `src/videosummary/summarize/openai_compat.py` 新增 `_attempt_timeout(base, attempt)`：`min(base × attempt, base × 2)`；② DESIGN v1.18 §4.3：写明最坏总等待闭式公式 `(1 + 2 × max_retries) × timeout_seconds + (2^max_retries − 1)s`（默认 120s ≈ 847s） | `test_timeout_escalates_capped`（[120,240,240,240,240]）、`test_timeout_cap_scales_with_base`（base 300 → [300,600,600,600]）；A2 真实 elapsed 符合 1/2/2/2 公式；全量 102 passed |
| DR-M5-P1-03 [Minor]「读超时」与 httpx 整体 timeout 不符 | 接受并修改（选「改用 httpx.Timeout(read=...)」分支） | 评审请求动作「改用 `httpx.Timeout(read=...)` 或把文档改为整体请求超时」 | `_HttpxTransport.__call__`：`httpx.Timeout(connect=min(t,30), read=t, write=min(t,30), pool=min(t,30))`——仅 read 随 attempt 递增，connect/write/pool 固定 30s；DESIGN v1.18 §4.3 同步语义（`timeout_seconds` = 单次请求读超时基准） | 注入 transport 用例不受影响（fake transport 不经过 httpx）；全量 102 passed + compileall OK |
| DR-M5-P1-04 [Minor] 空内容真实证据停留在 v1.16 | 接受并修改（部分：真实重跑不可行，如实记录） | 评审请求动作「M5-A2 重跑 phase4a/4b；若真实 provider 仍空内容，记录重试次数/耗时」 | `M5-A2-evidence.md` §1 空内容节：自动化用例覆盖重试路径；A2 窗口内全文扫描 `empty_content` 事件 0 条（provider 随机行为无法人为触发，4a/4b 仍为唯一真实样本并已标注 v1.16 历史）——**如实记录，不虚构** | `a2-final-events.log` 扫描：empty_content 0 条；自动化两用例通过 |

## 2. 不接受项的理由

无。4 条全部接受；其中 P1-04 的「真实重跑」部分受 provider 随机性客观限制，以自动化覆盖 + 如实记录闭环（评审请求动作本身允许「若真实 provider 仍空内容」的条件式记录）。

## 3. 修改摘要（本轮）

- 设计文档：v1.17 → **v1.18**（变更清单 §0.1；§4.3 封顶公式/最坏预算/read 语义；勘误 v1.17「M1–M5 已验收行为不回退」表述；补 v1.17 基线哈希）。
- 代码：`openai_compat.py` 新增 `_attempt_timeout`；`_call_llm` 换用封顶公式；`_HttpxTransport` 超时构造按阶段拆分。
- 测试：`test_timeout_escalates_per_attempt` 改名/改断言为封顶语义（前缀断言避免多片干扰），新增 `test_timeout_cap_scales_with_base`。
- 验收：M5-A2 真实重验（timeout 失败 + 恢复）+ A1 状态标注。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（4/4）
- [x] 修改后有可复现命令与输出（M5-A2 真实证据 + 102 测试）
- [x] 单元测试通过：`pytest -q -p no:cacheprovider` → **102 passed**
- [x] 编译检查通过：`compileall -q src tests`
- [x] 真实环境重验：A2 阶段 3/4 通过（`M5-A2-evidence.md`）
- [x] 非目标未被引入：重试次数/退避/事件 schema 不变；无新增配置项；密钥/响应体不落盘（泄漏扫描 CLEAN）
