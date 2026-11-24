# M4 Gate C R2 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `7fa67a8`：M4-C1 的 3 条修复 |
| 基线 | `M4-C2-baseline.md`；设计 v1.12 `832e456e…` |
| 轮次 | **M4-C2 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 1 个 Minor 条件） |
| 结论 | **通过**：CR-M4-01 Major 与 CR-M4-02/03 Minor 已修复；79 个测试通过 |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（`7fa67a8`） | 说明 |
|---|---|---|---|
| CR-M4-01 [Major] 失效 summary 被误判 no-op | `CLOSED` | `app.py:79-93`、`:227` | 新增 `summary_valid_for_resume`：存在 + 六段 + `summary_key` 校验；失效/缺失/transcript 损坏均视为失效；`done` 分支改为有效性判定。新增 `test_resume_done_invalid_summary_requeues`（200 + queued + 内容被覆写）。 |
| CR-M4-02 [Minor] done 缺摘要无按钮 | `CLOSED`（缺摘要场景） | `static/index.html:115-125` | done 时拉详情，`!artifacts.summary` 显示按钮并改文案“补摘要”；`test_static_page` 断言 `artifacts.summary` 标记。 |
| CR-M4-03 [Minor] 参数无类型/范围校验 | `CLOSED` | `app.py:36-45`、`:189` | Pydantic `JobCreateIn`：`chunk_seconds>0`、`overlap_seconds>=0`、`StrictBool`、`list[str]`；非法 → 422；新增 `test_create_job_param_validation`。 |

## 2. 测试与回归

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
79 passed, 1 warning in 19.22s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 79 tests in 18.951s
OK
```

- `compileall` 通过。
- M1–M3 的 65 个历史用例包含在 79 个中并通过。
- 新增用例覆盖失效 summary、参数 422、done 缺摘要入口标记。

## 3. 剩余 Minor（Gate A 条件）

### CR-M4-04 [Minor] 静态页对 `done + summary.md 存在但失效` 仍不显示“补摘要”

- **依据**：`src/videosummary/web/static/index.html:123` 原句 `if (detail && detail.artifacts && !detail.artifacts.summary)`；`app.py:175-178` 的 `artifacts.summary` 只做 `is_file()`。
- **观察**：API 已能对失效 summary 补摘要（`summary_valid_for_resume`），但 UI 只判断“文件存在”，失效文件仍被当成 ready，按钮不显示；用户只能手工调 API。
- **影响**：CR-M4-01 的 Web 修复在浏览器入口上不完整；不影响 API 正确性。
- **请求动作**：`GET /api/jobs/{id}` 的 artifacts 增加 `summary_valid`（复用 `summary_valid_for_resume`），UI 用该字段；或 UI 在 done 时直接询问有效性。补 Gate A 浏览器检查。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- summary 有效性判定复用 M2 `summary_valid`，没有重复实现六段/缓存键逻辑。
- 参数校验用 Pydantic，非法 422 属 4xx，符合契约。
- SSE 终态/竞态、host 仅回环、URL-only、id 正则/路径包含、XSS textContent 均保持。
- 单 Worker/重启恢复/失败路径/密钥检查测试通过。
- 79 测试 + compileall 通过；无新增 Blocker/Major。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 1（CR-M4-04）。
- 结论：**M4 Gate C R2 通过**。M4 代码可进入 Gate A；CR-M4-04 在 Gate A 浏览器验收前修正/验证。
- 下一动作：
  1. `v2s serve` + 浏览器提交 B 站短视频 URL；
  2. 观察 SSE 阶段/终态、无重复重连；
  3. 验证 done 缺摘要/失效摘要的“补摘要”入口；
  4. 证据归档 `docs/review/records/evidence/m4/`。
- 若 Gate A 发现入口/浏览器问题，退回编码方修，不重开 M4 设计门。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-C1 | 2026-11-24 | `dd1f6d3` | 不通过 | 1 | 修复 |
| M4-C2 | 2026-11-24 | `7fa67a8` | **通过（1 Minor）** | 0 | M4 Gate A |
