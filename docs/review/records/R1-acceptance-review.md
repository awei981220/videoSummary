# R1 验收评审报告（Gate A）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M1 验收证据（AC-01）：`tests/test_e2e_fixture.py` + `docs/review/records/evidence/m1/` + `.acceptance/m1/bv1c-out/` |
| 基线 | `R1-acceptance-baseline.md`；代码基线 `1699bc3`；设计 v1.2 |
| 轮次 | Gate A R1 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：B 真实视频验收通过；A 自动化 fixture 缺“中断 → 续跑”用例（AR-01 Major），另有 2 个 Minor |

## 1. 评审范围与方法

- 逐条对照 `docs/DESIGN.md` v1.2 §6.1A（自动化）与 §6.1B（真实视频）。
- 运行 `pytest`/`unittest`，并独立核对 `.acceptance/m1/bv1c-out/` 的真实产物：`job.json`、`run.json`、`transcript.json`、`source.info.json`、分块 sidecar、ASR 缓存、mtime。
- 不评价 Gate D/C 已关闭的条款；本轮只看 AC-01 证据是否满足验收单。

## 2. §6.1A 自动化验收

| 验收点 | 期望（§6.1A） | 实际证据 | 判定 |
|---|---|---|---|
| A-1 fixture | 1205s 合成音频、595–607s 标记音、mock ASR | `test_e2e_fixture.py:59-69` 用 ffmpeg 生成；`MockASR` 按块返回固定句段 | ✅ |
| A-2 命令 | `python -m pytest -q -p no:cacheprovider` 可复现 | 完全权限下 `37 passed`；`unittest discover` 37 OK | ✅ |
| A-3 600s 边界 | 跨界句完整保留、全局时间正确 | `test_e2e_fixture.py:92-99`：`记录边界句完整版` 597.5–605.0，`第二块正常句` 611.0 | ✅ |
| A-4 无重复 | 残缺版被信任区丢弃 | 测试断言残缺版不在结果；`len(texts)==len(set(texts))` | ✅ |
| A-5 续跑不重切 | 有效块 mtime 不变 | 测试第二次运行后 chunk mtime 相等；但第二次运行是在 **首跑已 done** 之后，不是中断后续跑（见 AR-01） | ⚠️ 部分 |
| A-6 参数变化重切 | `chunk_seconds=300` 触发全部重切 | 测试断言块数 ≥5、`chunk_0000.wav` mtime 变化、sidecar 签名 300；未断言其余块（AR-02） | ⚠️ 部分 |
| A-7 端到端用例 | **首跑 → 中断 → 续跑 → 参数变化重跑** | 测试流程为“首跑完成 → 再次运行 → 参数变化”；没有模拟中断（无 transcribing/failed 状态、无部分 asr、无异常/终止） | ❌ |

> A-7 的依据：`docs/DESIGN.md:213` 原句“含端到端用例：首跑 → 中断 → 续跑 → 参数变化重跑”。

## 3. §6.1B 真实视频验收

| 验收点 | 期望（§6.1B） | 实际证据 | 判定 |
|---|---|---|---|
| B-1 输入 | ≥10 分钟 B 站视频，记录 URL/时间 | `source.info.json`：`id=BV1cAyYzxEaT`，`duration=810.453`，`upload_date=20261121`，标题《英伟达股价腰斩…》；URL 见记录 | ✅ |
| B-2 端到端 | 最终 `done` | `job.json` `stage=done, error=null`；`run.json` `duration_seconds=810.453313`、`chunk_count=2` | ✅ |
| B-3 断点续跑 | 不重复下载/归一化/切块 | `pre-resume-mtimes.txt` 与本地实际 `source.mp4`/`audio.wav`/`chunk_0000/0001.wav` 的 size+mtime 完全一致；`asr/chunk_0000.json` mtime 1795407348 未变，仅块 1 重转 | ✅ |
| B-4 600s 边界 | 590–610s 句子完整连续 | `transcript-585-615s.txt` 13 句；`[599.74–600.65] 这个因人而异，` 跨 600s 完整；接 `[600.85–604.33]`；实测最大句间空隙 0.6s | ✅ |
| B-5 无缺口/重复 | 合并按信任区去重 | 原始 ASR 274+107=381 句，合并 375 句，过滤 6 句，与记录一致 | ✅ |
| B-6 M1 摘要 | 跳过并明确提示 | 无 `summary.md`；记录中日志为 `[摘要] LLM 未配置，跳过摘要…` | ✅ |
| B-7 产物 | `job.json`/`run.json`/`transcript` 归档 | 证据副本与 `.acceptance` 实际产物哈希一致；`transcript.json` 61504 字节/375 段 | ✅ |

**B 部分结论：通过。** 真实视频证据链可核对：BV 号、时长、标题、分块 sidecar、ASR 缓存块哈希、375/381/6 句统计、600s 边界 13 句、mtime 均一致。

## 4. 发现

### AR-01 [Major] 自动化 fixture 缺少“中断 → 续跑”用例

- **依据**：`docs/DESIGN.md:213` 原句“含端到端用例：首跑 → 中断 → 续跑 → 参数变化重跑”；`docs/DESIGN.md:208-215` §6.1A。
- **观察**：
  - `tests/test_e2e_fixture.py:84-118` 的流程是：首跑完整跑完 → 第二次 `run_pipeline`（此时 `job.stage=done`）→ 参数变化。
  - 没有模拟 transcribing 阶段被终止、`asr/` 只完成部分块、或 `job.stage` 非终态/失败后 resume。
  - 真实视频 B 有中断证据，但 B 是**人工验收**；A 是设计要求的**自动化可复现**用例，B 不能替代 A 的自动化覆盖。
- **影响**：§6.1A 的“端到端用例”少一个必需场景；Gate A 不能证明中断恢复逻辑在自动化 fixture 中可重复。
- **请求动作**：给 `test_e2e_fixture.py` 增加一个中断用例（例如 MockASR 在块 1 抛异常/只写块 0 缓存，构造 `transcribing`/`failed` 状态）， resume 后断言：上游 mtime 不变、只补未完成块、最终 `done`。
- **状态**：`OPEN`

### AR-02 [Minor] 参数变化用例只断言首块重切，未证明“全部重切”

- **依据**：`docs/DESIGN.md:214` 原句“`chunk_seconds` 变化触发全部重切”。
- **观察**：`tests/test_e2e_fixture.py:112-117` 只断言 `len(mtimes_run3)>=5` 和 `chunk_0000.wav` mtime 变化；没有断言 `chunk_0001..0004` 全部重切。证据文档却写“全部重切”。
- **影响**：如果实现只重切首块，测试仍可能通过；证据不足以证明全部重切。
- **请求动作**：断言新 plan 的每个块 mtime 都变化（或旧 sidecar 签名全部失效），并同步证据文档。
- **状态**：`OPEN`（Minor，随 AR-01 一起修）

### AR-03 [Minor] 证据文档的命令/状态有过期或不一致

- **依据**：`docs/review/records/evidence/m1/AC-01-automated-fixture.md:15` 与 `AC-01-real-video.md:60`。
- **观察**：
  - `python -m unittest test_e2e_fixture -v` 从仓库根目录执行会 `ImportError`（实测）；应使用 `pytest -q -p no:cacheprovider` 或 `unittest discover -s tests -p test_e2e_fixture.py -v`。
  - `AC-01-real-video.md:60` 仍写“§6.1A 自动化 fixture 尚未提交”，但 `1699bc3` 已提交 fixture。
- **影响**：不影响自动化运行结果，但降低证据链可复现性与可信度。
- **请求动作**：改正命令与过期说明；保留真实视频记录的历史说明时，注明“后续已补 fixture”。
- **状态**：`OPEN`（Minor，非阻断）

## 5. 结论与下一动作

- 验收项：B 全部通过；A 的 A-1/A-2/A-3/A-4 通过，A-5/A-6 部分，A-7 缺失。
- 结论：**Gate A R1 不通过**（AR-01 Major）。这是验收门第 1 轮，不是 Gate D/C 第 4 轮。
- 下一动作：
  1. 编码方补 AR-01 的中断用例，顺手修 AR-02/AR-03；
  2. 重新冻结验收基线，进入 **Gate A R2**；
  3. R2 仍不通过则进入 Gate A R3；R3 仍不通过才输出《分歧摘要》（R-06/R-07）。
- 当前无设计/代码分歧，不需要人工裁定。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| Gate A R1 | 2026-11-23 | `1699bc3` + AC-01 证据 | 不通过 | 1（AR-01） | 补中断用例，进入 R2 |
