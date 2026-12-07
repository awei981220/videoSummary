# M5-A1 证据状态标注（2026-12-07 追加）

> 本文件是对 `M5-A1-evidence.md` 的状态标注，不修改原证据（append-only）。
> 依据：`docs/review/records/M5-P1-design-review.md` DR-M5-P1-01 / -04。

## 状态：v1.16 历史验收

`M5-A1-evidence.md` 及其归档文件（`phase0-*` ~ `phase4b-*`、`final-*`）的全部真实运行证据对应 **v1.16 时代码 `ba9dc6d`**：

- 阶段 3 的 `elapsed 1.40/1.25/1.26`（固定 1s 超时）与阶段 4a 的「空内容一次 giveup」是被 v1.17/v1.18 变更的两条行为（超时递增封顶、空内容可重试），**不能直接作为 v1.18 代码的验收依据**；
- 其中 **不受 v1.17/v1.18 影响**的验收结论仍然有效：全缓存复用（阶段 1）、缺片补算复用边界（阶段 2 的 mtime 核对）、schema/run_id/seq/终态/EventSink 契约、泄漏扫描 CLEAN、失败 run.json 留痕。

## v1.18 行为的验收接续

v1.18 代码（`1ca7d9a`）的对应真实证据见同目录：

- `a2-phase3-*`：超时失败重验（封顶递增 1/2/2/2s、持久化 error 收敛、giveup detail 带原文）；
- `a2-phase4b-*`：恢复补片重验（done）；
- `M5-A2-evidence.md`：A2 证据清单。

空内容可重试路径由自动化用例（`test_empty_content_retryable_exhaustion` / `test_empty_content_recovers_on_retry`）覆盖；真实 provider 空内容为随机行为，A2 窗口内若未复现则如实记录。
