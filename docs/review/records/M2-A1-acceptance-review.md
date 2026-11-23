# M2 Gate A R1 验收评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M2 真实验收证据：`.acceptance/m1/bv1c-out/` + `docs/review/records/evidence/m2/` |
| 基线 | `M2-A1-baseline.md`；设计 v1.7 `161e3918…`；M2 代码 `daa1de7` + Gate C 修补 `d9f3098`/`34d6cfa` |
| 轮次 | **M2-A1 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 2 个 Minor 条件） |
| 结论 | **通过**：§6.2A 8 条自动化 + §6.2B 真实 LLM 均满足；M2 验收完成 |

## 1. §6.2A 自动化验收

| 验收点 | 证据 | 判定 |
|---|---|---|
| A-1 六段式（固定顺序、空段“无”） | `test_six_sections`；`validate_sections` 实际 summary 为 True | ✅ |
| A-2 模板渲染（时间戳/序号/partials） | `test_template_rendering`：5 片、`[00:00:10]`、`第 1/5`、`第 5/5`、reduce 含 title/partials | ✅ |
| A-3 中断续跑（M2 fixture） | `test_interrupt_resume_partial_reuse`：片 0 成功后片 1 失败，resume 片 0 mtime 不变、只补未完成片、done | ✅ |
| A-4 缓存失效逐项 | `test_invalidation_keys`：map/model/language/max_tokens→partial+summary 重算；reduce 模板→仅 summary；base_url→复用 | ✅ |
| A-5 并发 | `test_concurrency`：`map_workers=4` 在飞 ≥2 且 ≤4；`map_workers=1` 串行；按片序合并 | ✅ |
| A-6 原子性与完整性 | `test_atomicity_and_integrity`：损坏 partial 重算、缺标题 summary 重算、无 `.tmp` | ✅ |
| A-7 开关组合 | `test_switch_combinations`：全新/已有摘要、`--no-summary`、resume 补摘要、false no-op | ✅ |
| A-8 未配置 LLM | `test_unconfigured_llm`：跳过、done、无 summary、resume 提示不报错 | ✅ |

命令：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
48 passed in 20.04s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests -p "test_summarize*.py" -v
Ran 10 tests in 14.462s
OK
```

## 2. §6.2B 真实 LLM 验收

| 验收点 | 实际证据 | 判定 |
|---|---|---|
| 产出 summary.md | `.acceptance/m1/bv1c-out/summary.md`，4267 字节；`job.json stage=done, error=null` | ✅ |
| 六段式 | 概览/要点（7 条）/脉络/细节/观点/行动齐全、顺序正确、正文非空 | ✅ |
| 脉络与逐字稿对应 | `[00:01:25]` 英伟达下跌 14% ↔ transcript `[00:01:26] 英伟达大跌百分之十四`；`[00:08:01]` 黄金定投区间 ↔ transcript `[00:08:01]` | ✅ |
| run.json model | `run.json.llm_model = "MiniMax-M3.1-Flash"` | ✅ |
| 无 api_key | 任务目录文本产物扫描 `api_key`/`Authorization`/`Bearer`/`sk-` 均 0 命中；summary_key/partial 无密钥 | ✅ |
| 上游零重做 | `source.mp4`/`audio.wav`/chunks/asr 的 size+mtime 与 M1 验收一致 | ✅ |
| 缓存键一致 | `summary_key` 与重新计算的 key 相等；2 个 partial key 与重新计算的 `_partial_key` 相等 | ✅ |

真实 LLM：2 片（纯文本 2995 + 2287 字符），map 2 次 + reduce 1 次，约 100s；模型 `MiniMax-M3.1-Flash`，`max_tokens=16384`。

## 3. Gate C 5 个 Minor 的收尾

| Finding | 状态 | 证据 |
|---|---|---|
| CR-M2-01 prompts 路径 | `CLOSED`（M3 packaging 留项） | `_default_prompts_dir` 支持 `VIDEOSUMMARY_PROMPTS_DIR`；README 说明；Gate A 以源码/`PYTHONPATH=src` 运行 |
| CR-M2-02 并发失败语义 | `CLOSED` | `shutdown(wait=True, cancel_futures=True)`；`test_parallel_failure_inflight_persist`；v1.7 措辞同步 |
| CR-M2-03 空段校验 | `CLOSED` | `validate_sections` 行锚定六段 + 正文非空；`test_empty_section_rejected` |
| CR-M2-04 run.json model | `CLOSED` | `pipeline` 从 `summarizer.signature()["model"]` 取；`test_six_sections` 断言 m1 |
| CR-M2-05 README 进度 | `CLOSED` | README 改为 M2 已实现、M3 待启动 |

## 4. 剩余 Minor（不阻断 M2）

### AR-M2-01 [Minor] 真实验收未直接执行 `v2s` 入口

- **依据**：设计 §6.2B 原句“命令：`v2s resume <任务目录>`”；`AC-02-real-llm.md:15` 实际用 `PYTHONPATH=src python -m videosummary.cli resume`；当前环境 `v2s` 不在 PATH。
- **观察**：两者调用同一 `main()`，摘要/续跑行为已验证；但没有直接验证安装后的 `v2s` 入口，且 `prompts/` 仍未随包安装（CR-M2-01 的 M3 部分）。
- **影响**：M2 源码/venv 验收有效；安装后的 CLI 入口留 M3。
- **请求动作**：M3 打包时把 `prompts/` 纳入 package data，并在干净 venv 用 `v2s resume` 复跑一次 M2 B；不阻断 M2 Gate A。
- **状态**：`OPEN`（Minor，M3 条件）

### AR-M2-02 [Minor] 证据文档版本引用过期

- **依据**：`AC-02-real-llm.md:3` 写“对应验收单：`docs/DESIGN.md` v1.6 §6.2B”；当前设计已 v1.7，§6.2B 语义未变。
- **观察**：证据正文的版本号落后一个修订；不影响产物，但降低可追溯性。
- **请求动作**：改为 v1.7（或注明 v1.6 验收、v1.7 仅措辞澄清）。
- **状态**：`OPEN`（Minor，收尾条件）

## 5. 结论与下一动作

- 验收项：A 8/8 通过；B 全部通过；Gate C 5 个 Minor 已闭合（CR-M2-01 的打包侧留 M3）。
- 结论：**M2 Gate A R1 通过**，M2 验收完成；剩余 2 个 Minor 不阻断 M2。
- 下一动作：
  1. M3 启动时处理 `prompts` package data、`v2s` 入口复跑、证据版本引用；
  2. M2 产物/证据与 M1 一起保留；
  3. 后续推送按 R-16 单独确认。
- 本轮无设计/代码分歧，不需要《分歧摘要》。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M2-A1 | 2026-11-23 | v1.7 / `34d6cfa` | **通过** | 0 | M2 完成，进入 M3 准备 |
