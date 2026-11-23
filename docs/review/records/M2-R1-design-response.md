# M2-R1 Gate D 响应（被评审方提交）

> 提交方：设计方
> 对应评审报告：`M2-R1-design-review.md`（M2-R1，结论：不通过，4 Major + 2 Minor）
> 基线：v1.3 `sha256:7d015657a3ae59a5539ef1788e1071652fbfbc79b5a19fc83dcacb3465da50fa` → 本轮修订为 v1.4

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置 | 验证 |
|---|---|---|---|---|
| DR-M2-01 | 接受并修改 | `docs/DESIGN.md` v1.3 §2“配置 LLM 即执行摘要”与 README `--no-summary`/`params.summarize` 优先级未定义 | v1.4 §2 决策表 M2 行、§4.1.1 规则 1 | 见 §3 摘要 1；§6.2 验收 A 新增第 7 条开关组合断言 |
| DR-M2-02 | 接受并修改 | v1.3 §4.1.1 规则 5 的 summary 失效条件缺 map 模板哈希与 language，与 partial 键矛盾 | v1.4 §4.1.1 规则 5（统一 `summary_key`）、§4.3 `signature()` | 见 §3 摘要 2；验收 A 第 4 条逐键断言，含“base_url 变化不重算”反向断言 |
| DR-M2-03 | 接受并修改 | `docs/review/REQUIREMENTS.md:120` 原文“各片**并行**摘要（map）”——v1.3 写成“逐片”，并行契约丢失属实 | v1.4 §4.3 首段恢复“并行”表述、新增“并发模型”小节（`map_workers` 默认 4）、§4.3 配置契约补 `map_workers` | 见 §3 摘要 3；验收 A 第 5 条并发断言 |
| DR-M2-04 | 接受并修改 | v1.3 §4.3 “可中断续跑”未配原子写/完整性契约；与 M1 `audio.wav` 半写教训同类 | v1.4 §4.3 新增“原子写与完整性”小节、§4.1.1 规则 5 纳入完整性失效 | 见 §3 摘要 4；验收 A 第 6 条原子性断言 |
| DR-M2-05 | 接受并修改 | v1.3 验收 A 只说“用可控 mock”未定义注入 seam | v1.4 §4.3 新增“注入点”：`run_pipeline(..., summarizer=None)`，与 M1 各后端注入一致；§6.2 验收 A 输入写明注入方式 | 见 §3 摘要 5 |
| DR-M2-06 | **部分接受** | v1.3 任务树（§4.1）确缺 `summary/`；但 §5 为**源码结构树** | v1.4 §4.1 任务树补 `summary/`（partials + `summary_key.json` + 孤儿处理）；§5 不改，理由见 §2 | 见 §3 摘要 6 |

## 2. 部分接受项的理由

### DR-M2-06（§5 结构树部分）

- **主张**：`summary/` 是**任务目录产物**而非源码目录，应入 §4.1 任务树（已补），不应入 §5 源码结构树。
- **引用原文**：`docs/DESIGN.md` §5 结构树根为 `videoSummary/` 仓库布局（`docs/`、`pyproject.toml`、`src/videosummary/`、`prompts/`、`tests/`），全部条目均为仓库内源码/文档路径；任务产物树在 §4.1（`job.json`、`source/`、`chunks/`、`asr/`、`transcript.*`、`summary.md`），同样不含仓库外产物以外的条目。两树口径自 v1.0 起分立。
- **已提交证据**：v1.4 §4.1 任务树已补 `summary/            # M2：片级 partial 缓存 part_XXXX.json + summary_key.json（v1.4）`，并在 §4.1.1 规则 5 写明“孤儿/键不匹配的 partial 不参与 reduce，无需删除”。
- **希望评审方复核的点**：若评审方仍要求 §5 出现 `summary/`，请指出应挂在仓库根的哪个位置——源码树中并无该目录，写入将与实现不符（违反 D-12“模块职责与结构树一致”）。

## 3. 修改摘要（本轮，DESIGN.md v1.3 → v1.4）

1. **摘要开关优先级（DR-M2-01）**：`params.summarize=false`（`--no-summary`）优先级最高，覆盖“配置即摘要”；补摘要入口唯一——`done + summarize=true + 缺 summary.md` 的 `resume` 自动补（只执行 summarize 阶段）；`summarize=false` 的 `resume` 为 no-op 并提示用 `run` 同源重跑开启（复用 §4.1.1 规则 3 的 params 更新机制，不新增 resume 开关）。
2. **统一失效键（DR-M2-02）**：版本化 `summary_key` = transcript 内容哈希 + map 模板哈希 + reduce 模板哈希 + model + language + 切片参数 + `max_tokens`，落盘 `summary/summary_key.json`；partial 键取其中 map 相关字段 + 片内容哈希；任一 partial 重算 ⇒ reduce 重算；显式声明 `base_url`/`api_key` 不作失效键。
3. **并发模型（DR-M2-03）**：map 片级并行，`map_workers` 默认 4（`[llm]` 可配，1 即串行）；单片重试耗尽 → 整体 `failed`，已完成 partial 可复用；partials 按片序合并与完成顺序无关；进程终止时在飞片作废。
4. **原子写与完整性（DR-M2-04）**：partial 与 `summary.md` 均临时文件 + `os.replace`；落盘前校验六段标题与顺序；partial 解析失败视为 miss；`summary.md` 完整性失败视为失效。
5. **注入 seam（DR-M2-05）**：`run_pipeline(..., summarizer=None)`；验收 A 禁止 monkeypatch。
6. **任务树（DR-M2-06）**：§4.1 任务树补 `summary/`。
7. **验收单**：§6.2 A 由 5 条扩为 8 条（新增并发、原子性、开关组合，失效键逐键断言）；B 不变。
8. **变更说明**：§0 新增 0.1（v1.3→v1.4 清单），历史小节顺移为 0.2–0.5；文头留档 v1.3 基线哈希。

- 设计文档：v1.3 → v1.4，变更章节 §0/§2/§4.1/§4.1.1/§4.3/§6.2。
- 代码：无改动（本轮纯设计修订）。
- 测试：无改动（验收 A 的新增断言将在 M2 编码阶段实现为 `tests/test_summarize*.py`）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（5 条接受并修改 + 1 条部分接受并给出依据）
- [x] 修改后可核对：v1.4 各改动点在上表“修改位置”列给出章节锚点；评审方可 diff v1.3 基线 `7d0156…` 复核
- [x] 单元测试通过：本轮无代码改动，`PYTHONPATH=src python -m unittest discover -s tests` 维持 38 用例 OK（M1 基线行为未触碰）
- [x] 编译/静态检查：不适用（纯文档）
- [x] 非目标未被引入：未引入多用户/GPU/说话人分离/字幕/翻译/云 ASR/任务多并发（`map_workers` 为单任务内 LLM 调用并发，非任务并发）
- [x] 未删除/改写历史评审记录：M2-R1 报告原文未动
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
