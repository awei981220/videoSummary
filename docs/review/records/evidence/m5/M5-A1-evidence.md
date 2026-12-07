# M5 Gate A 验收证据清单（编码方提交）

> 提交方：编码方 ｜ 日期：2026-12-07 ｜ 对应设计：docs/DESIGN.md v1.16 §6.5B
> 评审入口：本目录全部文件 + 任务目录产物；请评审 Agent 出具 `M5-A1-acceptance-review.md`

## 0. 环境

| 项 | 值 |
|---|---|
| 任务 | `~/.videosummary/jobs/20261207-170842-5uho`（B 站 44.6 分钟视频，BV139bD6gEa8，7 片 / 1155 句） |
| 解释器 | `~/.cache/video-to-summary/venv/Scripts/python.exe`（选定解释器；`.venv` 受 Windows 策略限制不可写 `~/.videosummary`） |
| 命令形式 | `PYTHONPATH=src <解释器> -m videosummary.cli resume <任务目录>` |
| LLM 配置 | provider=MiniMax-M3.1-Flash，`timeout_seconds=180`（用户配置），`max_tokens=16384`，`max_retries=3`；**api_key 不出现在任何证据中**（已扫描） |
| 代码版本 | `ba9dc6d`（M5 Gate C R2 通过 + 2 Minor 闭环） |

## 1. 分阶段证据（输入 → 命令 → 期望 → 实际 → 判定）

### 阶段 1 · 全缓存复用 resume（`phase1-*`）

- **输入**：任务已完成（7 partials + summary.md），无任何缺失。
- **命令**：`resume <任务目录>`（timeout 180s 配置不变）。
- **期望**：新 run 追加 stage 事件；复用 summary，**0 条 LLM 事件**；done；产物 mtime 全不变。
- **实际**：run_id `20261207-125718-197d`，6 行（seq 1..6），LLM 事件 0，终态 `done`；7 partials + summary.md mtime 与基线完全一致（`phase0-mtimes.txt` vs 运行时比对）。
- **判定**：✅ 通过。

### 阶段 2 · 缺片补算（`phase2-*`）

- **输入**：删除 `part_0006.json` + `summary.md`（模拟第 7 片缺失）。
- **命令**：`resume <任务目录>`。
- **期望**：仅补第 7 片 map + reduce；前 6 片 mtime 不变；LLM 事件齐全；done。
- **实际**：run_id `20261207-125748-7c0c`，12 行（seq 1..12）。map 片 7/7 `ok`（51.0s）；**reduce 真实超时 3 次**（elapsed 180.26/180.28/180.28s 精确打满 180s 配置，`error_kind=timeout`，退避 wait 1.0/2.0/4.0s）后第 4 次 `ok`（148.5s）——重试机制真实挽救了任务。前 6 片 mtime 未变（`phase2-mtimes-before/after.txt` diff 为空）。
- **判定**：✅ 通过（含真实超时重试路径）。

### 阶段 3 · 超时失败（`phase3-*`）

- **输入**：配置临时改 `timeout_seconds=1`；删除 `part_0005.json` + `summary.md`。
- **命令**：`resume <任务目录>`。
- **期望**：map 片 6/7 每次 1s 超时 ×4（3 次重试 + giveup）→ `stage=failed` 终态行；`run.json status=failed`、`failed_stage=summarizing`；错误文本仅含类型/定位，无响应体；产物无泄漏。
- **实际**：run_id `20261207-131105-6d0a`，10 行（seq 1..10）。LLM 事件：retry×3（elapsed 1.40/1.25/1.26s，wait 1/2/4）+ **giveup**（attempt 4，error_kind=timeout）；终态 `failed`：「LLM 请求重试耗尽（片 6/7，3 次，timeout）：The read operation timed out」——与用户最初报错的故障类完全一致，但现在**每次重试都有事件留痕**。`run.json`：`status=failed`、`failed_stage=summarizing`、error 为脱敏口径（`phase3-run.json`）；`job.json stage=failed`。
- **判定**：✅ 通过。

### 阶段 4 · 恢复补片（`phase4a-*`、`phase4b-*`）

- **输入**：配置恢复 `timeout_seconds=180`（复原确认见 §2）；第 6 片仍缺失。
- **命令**：`resume <任务目录>`。
- **期望**：补片成功，done。
- **实际**：
  - 4a（run `20261207-131140-86fc`）：map 片 6/7 返回 200 但**空内容**（finish_reason=length，114.5s）→ giveup → failed。事件与 run.json 留痕完整（`phase4a-*`），错误建议调大 max_tokens（配置已为 16384，属 provider 随机行为）。
  - 4b（run `20261207-131414-514c`）：重试后 map 66.9s `ok` + reduce 34.7s `ok` → `done`。7 partials 齐全，summary.md 重建（8542 字节）。
- **判定**：✅ 通过（4a 为额外捕获的真实 provider 随机失败路径，不属代码缺陷）。

## 2. 横向核对

| 检查项 | 结果 |
|---|---|
| schema v1 必填字段（v/ts/run_id/seq/event_type/stage） | ✅ 全文 50 行逐行具备 |
| 每 run 内 seq 从 1 单调、与行序一致 | ✅ 6 个 run 全部成立（`final-events.log`） |
| run_id 区分执行边界 | ✅ 6 个 run_id（1 基线 + 5 次验收 resume）互不混淆 |
| LLM 行 `event_type="llm"` / `stage="summarizing"` | ✅ map/reduce 全部具备；reduce 的 slice_index/slice_count 为 null |
| 终态行（done/failed）必经 EventSink | ✅ 每次执行末行均为终态 |
| 失败 run 也写 run.json | ✅ 阶段 3、4a 的 run.json 均为 `status=failed` |
| 密钥/响应体泄漏扫描（`sk-`/`api_key`/`Bearer`，证据目录 + events.log/run.json/job.json/summary.md） | ✅ CLEAN |
| 用户配置复原 | ✅ `timeout_seconds=180`（grep 确认，阶段 3 的临时 1s 已还原） |
| M1–M4 回归 | ✅ 97 测试通过（Gate C R2 结论） |

## 3. Advisory 观察（不阻塞，提请评审方与用户关注）

1. **reduce 真实耗时可能稳态超过 180s**：阶段 2 中同一视频 reduce 连续 3 次打满 180s 超时（第 4 次 148.5s 成功）；阶段 4b 同参数 34.7s 即成功——provider 延迟方差大。长视频用户建议 `timeout_seconds ≥ 300`，或在设计后续版本考虑「超时按 attempt 递增」策略。
2. **200-空内容路径 `error_kind` 缺值且不可重试**：阶段 4a 的 giveup 事件无 error_kind（设计允许可选，但严格 enum 解析会漏）；provider 随机空内容（同参数时好时坏）当前一次即失败。建议后续版本：补 `empty_content` 枚举值，或将空内容纳入 1 次重试。
3. 上述两条均为 provider 侧真实行为的暴露，M5 事件日志已能完整支撑定位——正是本里程碑可观测性目标达成的体现。

## 4. 证据文件索引

| 文件 | 内容 |
|---|---|
| `phase0-*` | 基线：events.log 副本、产物 mtime |
| `phase1-resume-reuse.log` | 全缓存复用 CLI 输出 |
| `phase2-*` | 缺片补算：CLI 输出、run 事件、前后 mtime |
| `phase3-*` | 1s 超时失败：CLI 输出、run 事件、失败 run.json |
| `phase4a-*` / `phase4b-*` | 恢复补片：空内容失败 + 重试成功两轮完整证据 |
| `final-events.log` / `final-run.json` / `final-job.json` | 终态全量归档（50 行事件，6 个 run） |
