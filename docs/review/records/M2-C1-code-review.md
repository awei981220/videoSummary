# M2 Gate C R1 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `daa1de7`：M2 摘要实现（`summarize/`、`pipeline`、`config`、`prompts`、`tests/test_summarize.py`） |
| 基线 | `M2-C1-baseline.md`；设计 v1.6 `7b09ff12…` |
| 轮次 | **M2-C1 / 3**（Gate C 第 1 轮） |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 5 个 Minor 条件） |
| 结论 | **Gate C 通过**：DR-M2-11/12 条件落地，46 个测试通过；5 个 Minor 进入 Gate A/收尾验证 |

## 1. DR-M2-11/12 条件核对

### DR-M2-11（M2 fixture 入口）→ `CLOSED`

- **定案**：v1.6 §6.2A 选项③——由 mock ASR 在信任区内产生 120 句 × 约 110 字符的长 transcript，走完整 `run_pipeline`，不新增“预置 transcript”入口。
- **代码/测试**：
  - `tests/test_summarize.py:66-88`：`LongMockASR` 按块返回 60/50/10 句，共 120 句；`run_pipeline` 完整走 ASR→transcript→summary。
  - `test_template_rendering` 断言 5 片（13200 字符 / 3000）；
  - `test_concurrency` 在 `map_workers=4` 下断言 `max_inflight >=2`，`map_workers=1` 时 =1。
- **判定**：入口与设计 v1.6 一致，条件关闭。

### DR-M2-12（partial 复用 fixture 映射）→ `CLOSED`

- **测试**：`tests/test_summarize.py:209-230`（`test_interrupt_resume_partial_reuse`）：
  - `map_workers=1`、`fail_on_slice=2`：片 0 成功写 `part_0000.json`，片 1 抛异常，片 2–4 不执行；
  - 首跑 `stage=failed`、无 `summary.md`；
  - resume 后 `part_0000.json` mtime 不变、只补缺失片、最终 `done`。
- **判定**：M2 fixture + 片 0 成功后失败 + partial mtime 断言均落地，条件关闭。

## 2. M2 需求追踪

| D-ID | 要求 | 实现 | 证据 | 结论 |
|---|---|---|---|---|
| D-03 OpenAI 兼容/配置 | `base_url`/`api_key`/`model` + 可选数值项 | `config.py`、`openai_compat._http_chat` | `test_config`、mock 测试 | 符合 |
| D-08 Summarizer Protocol | `summarize(segments, work_dir)` + `signature()` | `summarize/base.py`、`openai_compat.py` | 编译/测试 | 符合 |
| D-11 map-reduce | 3000 字符/片、并行 map、六段 reduce、模板 | `openai_compat.py:55-234` | `test_template_rendering`、`test_concurrency`、`test_six_sections` | 符合 |
| D-14 M2 验收 A | 8 条验收断言 | `tests/test_summarize.py` | 46 tests passed | 符合 |
| D-14 M2 验收 B | 真实 LLM + M1 任务 | 尚未执行 | — | 待 Gate A |
| D-17 长文 | 1h 直进、更长 map-reduce | 切片/并行 reduce | 静态 | 符合 |

## 3. 测试与 M1 回归

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
46 passed in 22.13s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 46 tests in 16.606s
OK
```

- M1 的 38 个用例全部包含在 46 个中并通过；`compileall` 退出码 0。
- `workspace-write` 下 `tempfile` 临时目录受限，测试以完全权限执行；该环境限制不影响代码判定。

## 4. 非阻断发现（Gate A/收尾条件）

### CR-M2-01 [Minor] `prompts/` 未随包安装，`PROMPTS_DIR` 只对源码树有效

- **依据**：`src/videosummary/summarize/openai_compat.py:34` 原句 `PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"`；`pyproject.toml:26-28` 只声明 `src` 包发现，未包含根目录 `prompts/`。
- **观察**：源码/`PYTHONPATH=src` 下 `parents[3]` 是仓库根，正常；`pip install` 后 `__file__` 在 site-packages，`parents[3]` 不再指向仓库根，prompts 也不在包数据中，摘要会 `FileNotFoundError`。
- **影响**：M2 Gate A 的 `v2s resume` 若运行的是已安装包而非源码/editable，会失败。
- **请求动作**：Gate A 前确认 `v2s` 的运行方式；M3 打包时把 `prompts/` 作为 package data 或改为可配置 `prompts_dir`。不阻断 M2 源码验收，但不能带入发布。
- **状态**：`OPEN`（Minor，Gate A/M3 条件）

### CR-M2-02 [Minor] map 失败时 `shutdown(wait=False)` 不会真正作废在飞片

- **依据**：`openai_compat.py:215-219` 注释“在飞片作废（结果不落盘）”，实际 `pool.shutdown(wait=False, cancel_futures=True)` 只取消排队任务，已在运行的 future 会继续执行并可能写 partial。
- **观察**：失败路径不等待运行中的线程；这些线程可能在 `summarize` 抛错后继续写 `part_*.json`。partial 本身有效，不会损坏，但“在飞片作废”的字面契约不成立；M4 长驻进程下与 resume 存在竞态窗口。
- **影响**：失败语义与设计/注释不一致；并发失败测试只覆盖 `map_workers=1`，未覆盖该路径。
- **请求动作**：二选一——等待在飞片结束（`wait=True`）并保留有效 partial，或真正取消并保证不落盘；补一个 `map_workers>1` 失败用例。
- **状态**：`OPEN`（Minor，Gate A 条件）

### CR-M2-03 [Minor] `validate_sections` 只查标题，未校验空段正文“无”

- **依据**：`openai_compat.py:77-85` 只查六个 `##` 标题及顺序；设计 §4.3 允许“空段保留标题、正文写‘无’”。
- **观察**：真实 LLM 可能返回空段落或省略正文，`validate_sections` 仍通过；验收 A-1 只对 mock 的 `SIX_SECTION_MD` 断言了 `## 观点\n无`，没有覆盖“LLM 返回空段”的情况。
- **影响**：真实 LLM 产出可能违反六段式空值规则，Gate A B 的人工核对才能发现。
- **请求动作**：在 `validate_sections` 或 Gate A 判定中增加“空段正文为无/非空”的检查；补 mock 用例。
- **状态**：`OPEN`（Minor，Gate A 条件）

### CR-M2-04 [Minor] 注入 summarizer 时 `run.json.llm_model` 仍取全局配置

- **依据**：`pipeline.py:192`、`:220` `llm_model = cfg.llm.model`；注入 `OpenAICompatSummarizer(model="m1")` 时，`cfg.llm.model` 可能为空。
- **观察**：M2 测试全部通过注入 summarizer，`run.json` 的 `llm_model` 与真实摘要器模型不一致；Gate A B 使用全局配置时不触发，但注入 seam 的契约不完整。
- **影响**：审计/复现时看 `run.json` 不知道实际模型；不影响摘要内容。
- **请求动作**：从 `summarizer.signature().get("model")` 或 `summarizer.config.model` 取 model；补断言。
- **状态**：`OPEN`（Minor，Gate A 条件）

### CR-M2-05 [Minor] README 仍写“当前进度：M1”

- **依据**：`README.md:12` 原句“当前进度：M1（pipeline 内核 + 重叠分块）”；同文件 `:26` 已描述 M2 摘要行为。
- **观察**：M2 实现已落地，进度描述过期。
- **影响**：用户/协作者对当前能力判断错误；不影响运行。
- **请求动作**：改为 M2 进度（或“M1 已完成，M2 实现中”）。
- **状态**：`OPEN`（Minor，收尾条件）

## 5. 通过项

- OpenAI 兼容请求、429/5xx 指数退避、4xx 不重试、密钥不落盘、`summary_key`/partial 键、六段校验、临时文件 + `os.replace`、`summary/` 任务树、开关组合、注入 seam 均已实现。
- 46 个测试覆盖 M2 A 的 8 条断言与 M1 回归；DR-M2-11/12 条件均通过。
- 非目标未被引入；`map_workers` 是单任务内并发，不违反“任务多并发”。

## 6. 结论与下一动作

- 阻断项统计（Gate C）：Blocker 0，Major 0，Minor 5（CR-M2-01–05）。
- 结论：**M2 Gate C R1 通过（带条件）**。M2 代码可进入 Gate A 真实 LLM 验收；上述 5 个 Minor 在 Gate A/收尾前处理。
- 下一动作：
  1. 编码方处理 CR-M2-01–05（至少 CR-M2-01/03/04 与 Gate A 相关）；
  2. 用真实 LLM 配置跑 M2 B：`v2s resume <M1 任务目录>`，核对六段、`run.json` model、无 api_key；
  3. 证据归档 `docs/review/records/evidence/m2/`，进入 Gate A。
- 若 Gate A 发现真实 LLM 行为不满足六段/空段/密钥要求，退回编码方修，不重开 M2 设计门。

## 7. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M2-C1 | 2026-11-23 | `daa1de7` / v1.6 | **通过（带 5 Minor）** | 0 | 处理 Minor，进入 Gate A |
