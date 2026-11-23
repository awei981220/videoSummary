# M2 R3 设计/需求评审报告（Gate D · 终评）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.5 的 M2 增量（DR-M2-07–10 修订） |
| 基线 | `sha256:dc613895ff51a19b87cfc6f0b0ff9b6163857849ba88ad95226634e814d6c014` |
| 轮次 | **M2-R3 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 2 个 Minor 条件） |
| 结论 | **通过**：R2 的 1 Major/3 Minor 全部闭合；M2 设计定稿，两个 fixture 入口/映射条件进入 Gate C 验证 |

## 1. R2 发现复核

| Finding | 状态 | 复核依据（v1.5） | 说明 |
|---|---|---|---|
| DR-M2-07 并发 fixture 单片 | `CLOSED` | `docs/DESIGN.md:300-301`、`311` | M2 fixture 120 句 × 约 110 字符 ≈ 12000+ 字符，按 3000 字符/片 ≥4 片；并发断言 `map_workers=4` 下 ≥2 且 ≤4，`map_workers=1` 对照。 |
| DR-M2-08 signature 漏 language | `CLOSED` | `docs/DESIGN.md:214` | `signature()` 字段已补 `language`。 |
| DR-M2-09 reduce 模板断言矛盾 | `CLOSED` | `docs/DESIGN.md:307-310` | 第 4 条拆成“map/model/language/max_tokens → partial+summary 重算；reduce 模板 → 仅 summary 重算；base_url → 均复用”。 |
| DR-M2-10 旧摘要处置 | `CLOSED` | `docs/DESIGN.md:159`、`313-316` | `run --no-summary` 同源重跑已有摘要任务：旧 `summary.md`/`summary/` 保留并提示；验收拆全新/已有两种情形。 |

## 2. 新发现（Minor 条件）

### DR-M2-11 [Minor] M2 fixture 的“直接 transcript”入口与 `run_pipeline(..., summarizer=mock)` 口径未打通

- **依据**：`docs/DESIGN.md:300` 原句“**直接构造 transcript 落盘（不走 ASR）**”；`docs/DESIGN.md:301` 原句“mock 一律经 `run_pipeline(..., summarizer=mock)` 注入”；`docs/DESIGN.md:216` 注入点定义。
- **观察**：M2 fixture 是预置 `transcript.json`，不走 ASR；但当前 `run_pipeline` 的语义是从 ingest/ASR 一路重建 transcript，设计没有定义“只对已有 transcript 执行 summarize”的入口（也没有 `transcript_path`/`skip_transcribe` 参数）。测试若直接调 `Summarizer.summarize(segments, ...)`，又不经过 `run_pipeline` 的 stage/resume；两条要求不能同时按字面实现。
- **影响**：M2 验收 A 的并发/缓存断言缺少明确入口；实现者可能自行发明一条设计外路径。
- **请求动作（Gate C 验证）**：在实现前明确并记录：① 直接调用 `Summarizer.summarize(segments, work_dir, ...)` 做并发/缓存测试；或 ② 给 `run_pipeline` 增加预置 transcript 入口；或 ③ 用 mock ASR 产生 120 句 transcript（即 M2 fixture 不再“不走 ASR”）。三选一，并让 `§6.2A` 与实际入口一致。设计门不因此重开；Gate C 必须核对。
- **状态**：`OPEN`（Minor，Gate C 条件）

### DR-M2-12 [Minor] 验收 A 第 3 条“partial 复用”没有明确绑定 M2 fixture

- **依据**：`docs/DESIGN.md:299` 原句“M1 fixture……4 个短句，仅 1 片——用于……单片续跑等不依赖片数的断言”；`docs/DESIGN.md:306` 原句“中断续跑：map 中途抛异常 → stage=failed → resume 后**已完成 partial 复用**……”。
- **观察**：M1 fixture 只有 1 片；若在这片失败，没有“已完成 partial”可复用。第 3 条需要 M2 fixture（≥4 片）并在**至少完成 1 片后**失败，才能证明 partial 复用。当前文字没有把第 3 条绑定到 M2 fixture，容易按 M1 fixture 写出“无 partial 可验”的测试。
- **影响**：验收 A 第 3 条可能名义通过但未验证 partial 复用。
- **请求动作（Gate C 验证）**：第 3 条明确使用 M2 fixture，在片 0 成功、片 1 失败，resume 后断言片 0 partial mtime 不变、只补片 1+；同步 §6.2A 输入表。
- **状态**：`OPEN`（Minor，Gate C 条件）

## 3. 通过项

- M2 fixture 片数可核算：120×110=13200 字符，按 3000 字符/片、句边界切分 ≥4 片；并发断言可执行。
- 摘要开关优先级、`summary_key`、并行 `map_workers`、原子写/完整性、mock 注入、旧摘要保留均已形成可实施契约。
- 六段式、模板变量、密钥不落盘、4xx/5xx/429 重试、真实 LLM 验收 B 保持一致。
- 非目标未变；`map_workers` 是单任务内并发，不违反“任务多并发”。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 2（DR-M2-11/12）。
- 结论：**M2-R3 通过（带条件）**。M2 设计门关闭，设计定稿为 v1.5。
- 两个 Minor 不重开设计轮次；它们进入 **M2 Gate C 验证清单**：编码方实现验收 A 时必须明确入口与第 3 条 fixture 映射；Gate C 报告逐条核对。
- 下一动作：进入 M2 编码（Gate C）；M2 代码通过后再做真实 LLM 验收（Gate A）。
- 若 Gate C 发现这两个条件无法落地，退回编码方修测试/入口，不进入第 4 轮设计评审。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M2-R1 | 2026-11-23 | v1.3 `7d0156…` | 不通过 | 4 | 修订 v1.4 |
| M2-R2 | 2026-11-23 | v1.4 `9b60f2…` | 不通过 | 1 | 修订 v1.5 |
| M2-R3 | 2026-11-23 | v1.5 `dc6138…` | **通过（带 2 条件）** | 0 | M2 Gate C；条件进验证清单 |
