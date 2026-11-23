# M2 R2 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.4 的 M2 增量（DR-M2-01–06 修订） |
| 基线 | `sha256:9b60f2e0fc7188acea72b469b44db96e6051757478082752bb25ceeb8a88bab0` |
| 轮次 | **M2-R2 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：R1 的 4 个 Major/2 个 Minor 基本闭合；但并发验收输入与断言矛盾（DR-M2-07 Major），另有 3 个 Minor |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（v1.4） | 说明 |
|---|---|---|---|
| DR-M2-01 摘要开关冲突 | `CLOSED` | `docs/DESIGN.md:85`、`145`、`295` | `params.summarize=false` 优先级最高；`done+true+缺 summary` 自动补；`false` 的 resume no-op；验收 A 第 7 条覆盖。 |
| DR-M2-02 summary 失效键 | `CLOSED` | `docs/DESIGN.md:155`、`202`、`292` | 统一 `summary_key`：transcript 哈希 + map/reduce 模板 + model + language + 切片参数 + max_tokens；`base_url`/api_key 显式非失效键；partial 与 summary 共用。签名遗漏 language 见 DR-M2-08。 |
| DR-M2-03 map 并行 | `CLOSED` | `docs/DESIGN.md:182`、`208`、`219`、`293` | 恢复“并行”，`map_workers` 默认 4，片级失败边界、按片序合并；验收 A 第 5 条。并发 fixture 问题见 DR-M2-07。 |
| DR-M2-04 原子写/完整性 | `CLOSED` | `docs/DESIGN.md:221`、`155` | partial/summary.md 临时文件 + `os.replace`；六段标题校验；损坏 partial 视为 miss；summary 完整性失败视为失效。 |
| DR-M2-05 mock 注入 seam | `CLOSED` | `docs/DESIGN.md:204`、`286` | `run_pipeline(..., summarizer=None)`；验收 A 明确禁止 monkeypatch。 |
| DR-M2-06 `summary/` 目录 | `CLOSED`（部分接受） | `docs/DESIGN.md:125` | 任务树已补 `summary/`；设计方主张 §5 是源码树、不应放任务产物，理由成立，接受。 |

## 2. 新发现

### DR-M2-07 [Major] 并发验收要求“≥2 片在飞”，但指定输入只有单片

- **依据**：`docs/DESIGN.md:286` 原句“**输入**：M1 fixture 产物（合成 1205s 音频 + mock ASR 的 transcript）”；`docs/DESIGN.md:293` 原句“mock 记录最大在飞片数 **≥2** 且 ≤ `map_workers`”；`docs/DESIGN.md:184` 切片规则“约 3000 字符/片”。
- **观察**：
  - M1 fixture 的 mock ASR 只返回 4 个短句（`tests/test_e2e_fixture.py:36-53`，总文本约几十字符），按 3000 字符/片只会切出 **1 片**。
  - 1 片在 `map_workers=4` 下最大在飞片数只能是 1，无法满足“≥2”；§6.2A 第 5 条在指定输入下不可执行。
  - 设计没有给出一个多片 fixture（例如长 mock transcript、`slice_chars` 参数或专门 fixture），也没有把“M1 fixture”改成“M2 fixture”。
- **影响**：M2 验收 A 的并发断言无法按文档复现；要么测试被迫自定义一个未写进设计的 fixture，要么该条验收永远失败。
- **请求动作**：在 §6.2A 明确定义一个可产生 **≥2 片** 的 fixture（长 transcript 或可配置 `slice_chars`），写清片数、`map_workers` 和期望；或者把并发断言从“M1 fixture”移到专用 M2 fixture。两者选一，并保持“M1 fixture”用于边界/续跑。
- **状态**：`OPEN`

### DR-M2-08 [Minor] `signature()` 漏了 `language`，与 `summary_key` 定义不一致

- **依据**：`docs/DESIGN.md:155` 原句 `summary_key` 含 **language**；`docs/DESIGN.md:202` 原句 `signature()` 的字段为“backend / model / 切片参数 / map 与 reduce 模板哈希 / max_tokens”，没有 language，且称其“即 summary_key 摘要侧字段”。
- **观察**：若实现直接用 `signature()` 组 `summary_key`，language 会丢失；language 变化时 partial/summary 可能不失效，与验收 A 第 4 条“language 变化 → 全部重算”冲突。
- **影响**：缓存键实现歧义；验收 A 的 language 断言可能失败。
- **请求动作**：把 `language` 加进 `signature()`，或明确“pipeline 在 signature 之外附加 language”，并让验收断言按该口径。
- **状态**：`OPEN`（Minor）

### DR-M2-09 [Minor] 验收 A 第 4 条把 reduce 模板变化也写成“相关 partial 全部重算”

- **依据**：`docs/DESIGN.md:292` 原句“map 模板 / reduce 模板 / model / language / max_tokens 任一变化 → **相关 partial 与 summary.md 全部重算**”；`docs/DESIGN.md:155` 原句 partial 键只含 map 相关字段，reduce 模板不参与 partial 键。
- **观察**：reduce 模板变化按设计只需 `summary.md` 重算，partial 应复用；验收句却写“相关 partial 与 summary.md 全部重算”，如果测试逐键断言 partial，会与设计矛盾；如果只断言 summary，措辞又不清楚。
- **影响**：验收断言与缓存契约不一致，容易写出错误测试。
- **请求动作**：把第 4 条拆成“map 模板/model/language/max_tokens → partial 相关重算 + summary 重算；reduce 模板 → 仅 summary 重算；base_url → 不重算”，逐项写清。
- **状态**：`OPEN`（Minor）

### DR-M2-10 [Minor] `summarize=false` 作用于已有 summary 的任务时，旧 summary 的处置未定义

- **依据**：`docs/DESIGN.md:145` 原句“`done + params.summarize=false` → `resume` 仍为 no-op”；`docs/DESIGN.md:295` 验收 A 第 7 条“已配置 LLM + `--no-summary` → **无 summary.md**”。
- **观察**：如果任务已有 `summary.md`，用户用 `run` 同源重跑并 `--no-summary`，设计没有说删除旧 summary/partial，还是保留；验收“无 summary.md”只对全新任务成立，对已有任务不成立。
- **影响**：产品行为与验收措辞不一致；用户可能看到“已关闭摘要”却仍有旧摘要。
- **请求动作**：明确策略：删除旧 `summary.md`/partial，或保留并在提示中说明“旧摘要仍在”；验收 A 分别覆盖全新任务与已有摘要任务。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- 摘要开关优先级、补摘要入口、统一 `summary_key`、map 并行、`map_workers`、原子写/完整性、mock 注入 seam 均已在设计层闭合。
- `summary/` 任务树、孤儿 partial 处理、partial 解析失败重算、六段标题校验均有明确条款。
- 验收 A 由 5 条扩为 8 条，覆盖开关、并发、原子性、失效键；验收 B 保留真实 LLM 人工核对。
- 非目标未变，`map_workers` 属单任务内并发，不违反“任务多并发”非目标。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 1（DR-M2-07），Minor 3（DR-M2-08/09/10）。
- 结论：**M2-R2 不通过**。设计方需修订 v1.5，重点修复并发 fixture 的可执行性，并顺手闭合 3 个 Minor。
- 下一动作：
  1. 设计方提交 `M2-R2-design-response.md`；
  2. 修订 `docs/DESIGN.md` v1.5；
  3. 冻结新基线，进入 **M2-R3**（最后一轮）。
- 若 M2-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不再自动进入第 4 轮。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M2-R1 | 2026-11-23 | v1.3 `7d0156…` | 不通过 | 4 | 修订 v1.4 |
| M2-R2 | 2026-11-23 | v1.4 `9b60f2…` | 不通过 | 1（DR-M2-07） | 修订 v1.5，进入 M2-R3 |
