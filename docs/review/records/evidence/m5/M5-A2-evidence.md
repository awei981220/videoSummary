# M5-A2 验收证据清单（v1.18 行为重验，编码方提交）

> 提交方：编码方 ｜ 日期：2026-12-07 ｜ 代码：`1ca7d9a`（DESIGN v1.18）
> 对应评审要求：`M5-P1-design-review.md` DR-M5-P1-01 / -04（M5-A1 证据失效与空内容真实证据）
> 前置标注：`M5-A1-evidence.STATUS.md`（A1 降级为 v1.16 历史验收）

## 0. 环境

同 M5-A1（同一 44.6 分钟真实任务、同一解释器与命令形式、同一 provider 配置；`timeout_seconds` 阶段 3 临时 1s 后复原 180s，grep 确认）。LLM 配置参数不变，api_key 不出现在任何证据中。

## 1. 分阶段证据（输入 → 命令 → 期望 → 实际 → 判定）

### A2 阶段 3 · 超时失败重验（`a2-phase3-*`）

- **输入**：v1.18 代码；配置 `timeout_seconds=1`；删除 `part_0005.json` + `summary.md`。
- **期望**（对应 P1-01 的 v1.18 预测）：超时按封顶递增（1/2/2/2s）；持久化 error 收敛（AR-M5-01）；giveup 事件 detail 带底层原文。
- **实际**：run `20261207-142348-ad62`，10 行（seq 1..10）。
  - LLM 事件：retry×3 + giveup，elapsed **1.43 / 2.29 / 2.28 / 2.26s**——与 `min(1×n, 2×1)` 封顶公式一致（v1.16 固定 1s 时为 1.40/1.25/1.26）；
  - `run.json error` = 「LLM 请求重试耗尽（片 6/7，3 次，timeout）」——**不含** `The read operation timed out`（AR-M5-01 真实闭环，`a2-phase3-run.json`）；
  - giveup 事件 detail **含**原文（底层原文只进事件 detail 路径）；
  - 终态 `failed`；退避 wait 1/2/4s 不变。
- **判定**：✅ 通过。

### A2 阶段 4 · 恢复补片重验（`a2-phase4b-*`）

- **输入**：配置复原 `timeout_seconds=180`；第 6 片仍缺失。
- **期望**：补片成功、done、7 片齐全、无泄漏。
- **实际**：run `20261207-142421-222d`，9 行；map 片 6/7 `ok`（57.2s，首次尝试即成功）+ reduce `ok`（41.8s）→ `done`；7 partials + summary.md 齐全；`run.json status=done`。
- **判定**：✅ 通过。

### 空内容路径（P1-04）

- 自动化覆盖：`test_empty_content_retryable_exhaustion`（耗尽：retry×3+giveup、wait 1/2/4、脱敏保持）、`test_empty_content_recovers_on_retry`（重试后恢复）——注入 transport 走生产重试循环。
- 真实 provider 复现：A2 执行窗口内全文扫描 `empty_content` 事件 **0 条**（该行为是 provider 随机的，无法人为触发；M5-A1 的 4a/4b 仍是唯一真实样本，已随 A1 标注为 v1.16 历史验收）。**如实记录，不虚构证据**；若后续真实复现，按 giveup/retry 事件自然留痕。

## 2. 横向核对

| 检查项 | 结果 |
|---|---|
| 全文事件行数 / run 数 | **69 行** / 8 个 run_id（A1 50 行 + A2 19 行）/ 18 个 LLM 事件，每 run seq 从 1 单调（P2-02 更正） |
| v1.18 封顶递增真实表现 | elapsed 1.43/2.29/2.28/2.26 ≈ 公式 1/2/2/2 ✓ |
| AR-M5-01 持久化收敛（真实） | run.json error 无底层原文 ✓ / giveup detail 有原文 ✓ |
| 密钥/令牌泄漏扫描 | 任务产物 CLEAN；证据目录仅文档自身描述文本误报（`M5-A1-evidence.md:62` 的扫描说明行），无真实泄漏 |
| 用户配置复原 | `timeout_seconds=180` ✓ |

## 3. 证据文件索引

| 文件 | 内容 |
|---|---|
| `a2-phase3-timeout-fail.log` / `a2-phase3-events.log` / `a2-phase3-run.json` | 超时失败重验（封顶递增 + 收敛口径） |
| `a2-phase4b-recover.log` / `a2-phase4b-events.log` | 恢复补片重验（done） |
| `a2-final-events.log` | A2 后全量事件（80 行） |
| `M5-A1-evidence.STATUS.md` | A1 降级标注（v1.16 历史验收） |
