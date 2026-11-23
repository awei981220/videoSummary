# M2 R1 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.3 的 M2 增量（§2、§4.1.1、§4.3、§5、§6.2） |
| 基线 | `sha256:7d015657a3ae59a5539ef1788e1071652fbfbc79b5a19fc83dcacb3465da50fa` |
| 轮次 | **M2-R1 / 3**（M1 Gate D 已关闭；M2 为新里程碑范围） |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、2 个 Minor |

## 1. 范围与方法

- 对照 `docs/review/REQUIREMENTS.md` 的 D-03（LLM）、D-08（架构/接口）、D-11（map-reduce）、D-14（M2 验收）、D-17（长文风险）与 §3 非目标。
- 检查 v1.3 新增的摘要开关、Summarizer Protocol、模板/缓存键、失败重试、密钥处理、M2 验收单。
- 只评审设计；不评价尚未实现的 M2 代码。

## 2. 逐条判定

| 条目 | 结论 | 依据 | 说明 |
|---|---|---|---|
| D-03 OpenAI 兼容 | 部分 | `docs/DESIGN.md:64`、`189-194` | 三要素配置、默认空、密钥不落盘都明确；但与 `--no-summary` 的优先级未定义（DR-M2-01）。 |
| D-08 Summarizer 接口 | 部分 | `docs/DESIGN.md:68`、`184-187` | Protocol 两方法清晰；mock 注入 seam 未定义（DR-M2-05）。 |
| D-11 map-reduce | **不符合** | `docs/review/REQUIREMENTS.md:120`；`docs/DESIGN.md:167`、`186` | 原要求“各片**并行**摘要”，v1.3 写“各片摘要”/“map（逐片）”，并行契约消失（DR-M2-03）。 |
| D-14 M2 验收 | 部分 | `docs/DESIGN.md:261-280` | A/B 验收单方向正确；开关/缓存/原子性契约未闭合（DR-M2-01/02/04）。 |
| D-17 长文摘要 | 符合 | `docs/DESIGN.md:304`；`4.3` | 1 小时直进、更长 map-reduce 的思路保留。 |
| §3 非目标 | 符合 | `docs/DESIGN.md:73-75` | 未引入多用户/GPU/分离/字幕/翻译/云 ASR/任务并发。 |

## 3. 发现

### DR-M2-01 [Major] `--no-summary` / `params.summarize` 与“配置即摘要”冲突，补摘要入口未定义

- **依据**：`docs/DESIGN.md:71` 原句“**配置 LLM 即执行摘要**；未配置则跳过……”；`docs/DESIGN.md:122` `params` 含 `summarize`；`README.md:8` 原句 `v2s run ./本地视频.mp4 -o ./out --no-summary`；`src/videosummary/cli.py:42` 的 `--no-summary` 选项。
- **观察**：v1.3 只写了“配置即摘要 / 未配置跳过”，没有定义 `--no-summary`（`params.summarize=false`）是否优先于“配置即摘要”；§4.1.1 规则 1 又说 `done` 缺 `summary.md` 可 `resume` 补摘要——对一个明确用了 `--no-summary` 的任务，resume 应该补还是跳过，存在两种相反解释。
- **影响**：用户显式“只要逐字稿”的意图可能被覆盖；resume 可能意外产生摘要，或反过来无法补摘要；M2 验收 A 没有覆盖该组合。
- **请求动作**：写死优先级与入口：① `--no-summary`/`params.summarize=false` 是否高于“配置即摘要”；② 后续补摘要是否需要显式开关（如 `resume --summarize`）还是自动；③ `done + params.summarize=false + 缺 summary.md` 时 resume 的行为。
- **状态**：`OPEN`

### DR-M2-02 [Major] `summary.md` 失效键不完整，且与 partial 缓存键矛盾

- **依据**：`docs/DESIGN.md:140` 原句“片级 partial 缓存……缓存键 = 片内容哈希 + map 模板哈希 + model + language……`summary.md` 在 transcript.json 内容哈希、reduce 模板哈希、model、切片参数任一变化时整篇重算”；`docs/DESIGN.md:182` 模板哈希参与缓存键；`docs/DESIGN.md:202` partial 复用规则。
- **观察**：
  - partial 键包含 **map 模板哈希 + language**，但 `summary.md` 的失效条件只列 transcript 哈希、**reduce** 模板、model、切片参数；没有 map 模板与 language。
  - 因此 map 模板或 language 变化时，partial 会重算，但已存在的 `summary.md` 仍可能被判定有效并复用——reduce 的输入已经变了，summary 却还是旧的。
  - `base_url`、`max_tokens` 等 `[llm]` 配置同样不在 summary 失效键中；换端点或改 token 上限可能复用旧摘要（至少应明确声明“不作为失效键”）。
- **影响**：模板可替换、语言可配置是 D-11/D-03 的承诺；当前契约会产生“partial 已更新、summary.md 仍旧”的静默不一致。
- **请求动作**：给出唯一的 `summary_key`（建议：transcript 内容哈希 + map 模板哈希 + reduce 模板哈希 + model + language + 切片参数 + 显式列出的 LLM 输出参数），partial 与 `summary.md` 共用同一版本化键；凡 partial 失效，reduce 必须重算。
- **状态**：`OPEN`

### DR-M2-03 [Major] D-11 的“各片并行摘要”在 v1.3 中消失，接口写成“逐片”

- **依据**：`docs/review/REQUIREMENTS.md:120` 原文“**各片并行摘要（map）**”；`docs/DESIGN.md:167` v1.3 只写“各片摘要（map）”；`docs/DESIGN.md:186` 写“map（**逐片**，带 partial 缓存）”。
- **观察**：v1.3 没有说明 map 是否并行、并发上限、单片刻失败如何影响其它片；接口措辞“逐片”更接近串行。M2 验收 A 也没有并发/顺序断言。
- **影响**：实现即使完全串行也能通过现有验收，但违反 D-11 已确认的并行要求；长视频摘要耗时不可控。
- **请求动作**：明确 map 的并发模型（并行、最大 worker 数、失败/取消/重试的片级边界），或由人工重新确认“M2 改为串行”并记录需求变更；验收单加相应断言。
- **状态**：`OPEN`

### DR-M2-04 [Major] `summary.md` / partial 的原子写与完整性校验未定义，“可中断续跑”缺少落地契约

- **依据**：`docs/DESIGN.md:186` 原句“幂等，**可中断续跑**”；`docs/DESIGN.md:202` partial 落盘规则；M1 的同类教训 `docs/DESIGN.md:136`（`audio.wav` 写临时文件后 `os.replace`）。
- **观察**：
  - v1.3 没有规定 `summary.md` 是否原子写（tmp + `os.replace`）、写完后是否校验六个二级标题齐全。
  - 中断可能留下半写的 `summary.md`；resume 的失效键只比较输入（transcript/模板/model/切片），不校验摘要文件完整性，可能把半成品当有效。
  - partial JSON 也可能半写/损坏；契约没有说解析失败应按 miss 重算。
- **影响**：与 M1 已修复的“半写 audio.wav”同类；M2 的“可中断续跑”会在最关键的最终产物上失效。
- **请求动作**：规定 `summary.md` 临时文件 + `os.replace`；完成前校验六段标题/顺序；partial JSON 解析失败视为未命中；把“完整性校验失败”纳入 resume 的失效条件。
- **状态**：`OPEN`

### DR-M2-05 [Minor] M2 验收 A 使用 mock LLM，但没有定义注入 seam

- **依据**：`docs/DESIGN.md:263-273` 验收 A“Summarizer 用可控 mock（按片返回……可注入指定片抛异常）”；`docs/DESIGN.md:184-187` Summarizer Protocol。
- **观察**：没有说明 pipeline 如何注入 mock（构造参数、`summarizer=`、还是假 OpenAI 服务）；现有 M1 pipeline 仍直接实例化 `OpenAICompatSummarizer`，没有摘要器注入点。
- **影响**：验收 A 的“可复现 mock”缺少契约，容易退化为 monkeypatch 或依赖网络；测试稳定性差。
- **请求动作**：像 M1 的 `audio_backend`/`segmenter`/`asr_backend` 一样，给 `run_pipeline` 增加 `summarizer` 注入参数（或明确假服务方案），并写入验收 A。
- **状态**：`OPEN`（Minor）

### DR-M2-06 [Minor] `summary/` 产物目录没有进入任务树/结构树

- **依据**：`docs/DESIGN.md:140` 使用 `summary/part_XXXX.json`；`docs/DESIGN.md:104-113` 任务树只有 `summary.md`；`docs/DESIGN.md:210-233` 结构树没有 `summary/`。
- **观察**：partial 缓存是 M2 续跑的关键产物，但两处目录清单都没有它；`prompts/` 已补入结构树（`:232`），`summary/` 未补。
- **影响**：实现/验收时产物位置不明确；后续 service 扫描和清理规则缺少依据。
- **请求动作**：把 `summary/` 加入任务树与 §5 结构树，并说明孤儿/损坏 partial 的处理。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- 六段式字段、空值规则、模板变量、切片保留时间戳保持 v1.1 的清晰度。
- LLM 配置优先级、密钥不落盘、4xx/5xx/429 重试语义、partial 缓存方向正确。
- M2 验收单的 A（mock LLM）与 B（真实 LLM + M1 真实任务）结构合理，B 的“run.json 记 model、无 api_key 明文”是可判定的。
- 非目标未被引入。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 4（DR-M2-01/02/03/04），Minor 2（DR-M2-05/06）。
- 结论：**M2-R1 不通过**，设计方需在 R2 前逐条响应并修订 `docs/DESIGN.md` v1.4。
- 下一动作：
  1. 设计方提交 `M2-R1-design-response.md`；
  2. 修订 v1.4，重点闭合：摘要开关优先级、统一 summary 失效键、map 并发、summary/partial 原子性；
  3. 冻结 M2 新基线，进入 **M2-R2**。
- 若 M2-R3 仍不通过：按 R-06/R-07 输出分歧摘要，不再自动进入第 4 轮；M2 的轮次与 M1 的 R1–R3 分开计数。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M2-R1 | 2026-11-23 | v1.3 `7d0156…` | 不通过 | 4 | 设计方修订 v1.4，进入 M2-R2 |
