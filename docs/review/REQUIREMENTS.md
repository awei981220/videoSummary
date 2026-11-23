# videoSummary 需求基线索引（D-xx）

> 版本：1.0 ｜ 基线：`docs/DESIGN.md` @ `sha256:2dbf827498d3370269b671f8babc51c1360da15eeb6c70401bbd326ef8a67e2d`（2026-11-23）
> 用途：把 `docs/DESIGN.md` 中**已经敲定**的内容编成可引用的 `D-xx`，让每条评审结论都能落到原文。
> 原则：本文件是索引，不是新需求。任何转述与 `docs/DESIGN.md` 冲突，以 `docs/DESIGN.md` 原文为准；需要改需求时走设计变更评审（`R-13`），不得在本文件里“顺手改”。

## 使用方式

- 评审报告引用格式：`依据 D-09（docs/DESIGN.md:46-58，原文“jobs/<job_id>/…”）`。
- “判定标准”是评审方为可执行而拆出的检查点，**不增加原文没有的义务**；若检查点超出原文，必须在报告中注明“评审方推导”并交设计方确认。
- “证据要求”说明什么材料能证明该条被满足；没有证据的“已实现”不算通过。

## 一、定位与已确认决策

### D-01 产品定位

- **原文**：“一条命令 / 一个网页，把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 结构化摘要**。转写全程本地（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 LLM API。”
- **位置**：`docs/DESIGN.md:6-9`
- **判定标准**：
  1. 输入支持视频 URL 与本地音视频文件；
  2. 输出包含带句级时间戳的逐字稿与结构化摘要；
  3. 语音转写在本机完成；
  4. 只有摘要阶段访问 LLM API。
- **证据要求**：端到端命令与产物（`transcript.txt`/`transcript.json`/`summary.md`）；时间戳样例；ASR 为本地 FunASR 的依赖/调用证据；除摘要外无出网调用。
- **适用**：Gate D、Gate C、Gate A（M1 先覆盖 1、3 与 2 的逐字稿部分）。

### D-02 交付形态

- **原文**：“交付形态 | **CLI + 本地 Web 服务**（同一内核，两个平级前端）”
- **位置**：`docs/DESIGN.md:15`
- **判定标准**：CLI 与本地 Web 服务都存在，且复用同一 Pipeline 内核，不是两套实现。
- **证据要求**：CLI 命令与 Web 路由调用同一内核的代码证据；M4 浏览器端到端记录。
- **适用**：Gate D、Gate C、Gate A（Web 为 M4）。

### D-03 摘要 LLM

- **原文**：“摘要 LLM | **OpenAI 兼容接口**（base_url / api_key / model 全可配；默认留空，测试时指定）”
- **位置**：`docs/DESIGN.md:16`
- **判定标准**：三个配置项均可配置；默认值为空；接口协议为 OpenAI 兼容；未配置时不伪造摘要。
- **证据要求**：配置文件/环境变量读取代码；一次真实兼容接口调用记录（M2）。
- **适用**：Gate D、Gate C（M2 起）。

### D-04 ASR 后端

- **原文**：“ASR 后端 | **仅 FunASR 本地**（接口抽象照留，便于以后扩展）”
- **位置**：`docs/DESIGN.md:17`
- **判定标准**：v0.1 只实现 FunASR 本地；保留可替换的后端抽象；不引入云 ASR。
- **证据要求**：后端接口定义 + FunASR 实现；无云 ASR 依赖/调用。
- **适用**：Gate D、Gate C、Gate A（M1）。

### D-05 分块边界

- **原文**：“分块边界 | **重叠分块**（600s 块 + 5s 重叠带，合并丢弃边缘）”
- **位置**：`docs/DESIGN.md:18`
- **判定标准**：默认块长 600s、重叠 5s；块窗口向两侧扩重叠带；合并时丢弃重叠带产生的重复/残缺结果。
- **证据要求**：分块计划与合并逻辑；覆盖边界句的单测；真实 600s 边界产物。
- **适用**：Gate D、Gate C、Gate A（M1）。

### D-06 项目名与位置

- **原文**：“项目名 / 位置 | videoSummary / `D:\kimi\Workspaces\videoSummary`”
- **位置**：`docs/DESIGN.md:19`
- **判定标准**：项目名、包名、入口与工作目录一致，不漂移。
- **证据要求**：`pyproject.toml`、包目录、入口点。
- **适用**：Gate D、Gate C。

### D-07 非目标（v0.1 明确不做）

- **原文**：“Web 多用户、GPU 加速、说话人分离、字幕导出（SRT/VTT）、翻译、云 ASR 后端、任务多并发。”
- **位置**：`docs/DESIGN.md:21-23`
- **判定标准**：v0.1 不实现、不默认启用、不为此增加依赖；若引入，判 Blocker（`R-11`）。
- **证据要求**：依赖清单、功能开关、代码路径检查；发现即登记。
- **适用**：Gate D、Gate C、Gate A。

## 二、架构与任务模型

### D-08 架构分层与接口

- **原文**：“CLI（typer）｜Web UI（无构建静态页 + fetch）… FastAPI 层：REST + SSE 进度推送 … JobRunner：任务状态机 + 单 Worker … Pipeline 内核：ingest → normalize → segment(重叠) → transcribe → summarize … 四个 Protocol 接口 Ingest / Audio / ASR / Summarizer。”
- **位置**：`docs/DESIGN.md:27-42`（接口行 `39-41`）
- **判定标准**：
  1. CLI 与 Web 平级，共用 Pipeline；
  2. FastAPI 暴露 REST 与 SSE；
  3. JobRunner 提供状态机与单 Worker；
  4. Pipeline 五阶段（ingest/normalize/segment/transcribe/summarize）；
  5. 接口抽象可枚举、可实现、可替换。
- **证据要求**：模块依赖图/代码；接口定义；M4 的路由与 SSE 记录。
- **备注**：原文“四个 Protocol”与 §5 的 `segment/base.py`、`audio/ffmpeg.py` 存在不一致，已登记为设计评审 `DR-01`；在该条澄清前，代码评审对接口数量的判定挂起。

### D-09 任务模型与断点续跑

- **原文**：“jobs/<job_id>/ … job.json # 状态机：queued → downloading → normalizing → segmenting → transcribing → summarizing → done/failed … 原子更新（写临时文件 + os.replace）… source/ audio.wav chunks/ asr/ … transcript.{txt,json} … summary.md … 服务重启后扫描 jobs 目录，非终态任务可从最后完成的阶段恢复 … Web 进度推送用 SSE … Worker 串行执行。”
- **位置**：`docs/DESIGN.md:44-58`
- **判定标准**：
  1. 任务根为 `jobs/<job_id>/`，`job.json` 是状态与元数据的事实源；
  2. 状态迁移符合枚举，终态为 `done`/`failed`；
  3. 原子更新（临时文件 + `os.replace`）；
  4. 各阶段产物按约定落盘，可作为续跑依据；
  5. 非终态任务可从最后完成阶段恢复；
  6. SSE 推送进度；Worker 串行。
- **证据要求**：`job.json` 状态序列；原子替换代码/中断测试；断点续跑前后产物对比；M4 的 SSE 日志。
- **备注**：原文“非终态”与 CLI 的“补摘要”场景存在张力，已登记为 `DR-02`；在该条澄清前，代码评审对“DONE/FAILED 是否可续跑”的判定挂起。

### D-10 重叠分块算法

- **原文**：“块 i 名义区间: [i×600, (i+1)×600) … 块 i 切出窗口: 名义区间向两侧各扩 5s（首尾块只扩一侧）… 块 i 信任区: 名义区间本身 … 合并规则: 句段全局起点落在信任区内才采用 … 代价: 识别量增加 ≈ 2×5s/600s ≈ 1.7% … Segmenter 接口保留，v0.3 的 VAD 感知切分不动主干。”
- **位置**：`docs/DESIGN.md:60-72`
- **判定标准**：
  1. 名义区间、窗口、信任区三者的关系正确；
  2. 首块不向左扩、末块不向右扩；
  3. 合并只采纳“全局起点落在信任区”的句段；
  4. 重叠带不产生重复句；
  5. 识别量增量在约 1.7% 量级；
  6. Segmenter 是可替换接口。
- **证据要求**：分块/合并单测；真实边界句（600s 附近）的完整识别；接口定义。
- **适用**：Gate D、Gate C、Gate A（M1 核心）。

### D-11 摘要 map-reduce

- **原文**：“逐字稿按时间窗切片（~3000 字/片）→ 各片并行摘要（map）→ 合并成六段式结构化摘要（reduce）→ 模板放在 `prompts/`（jinja2，可替换）。LLM 未配置时跳过摘要并明确提示。”
- **位置**：`docs/DESIGN.md:74-76`
- **判定标准**：切片、map、reduce、六段式、模板可替换；未配置时跳过并提示。
- **证据要求**：M2 的摘要产物、模板文件、未配置/已配置两种运行记录。
- **适用**：Gate D、Gate C（M2）、Gate A（M2）。

### D-12 项目结构与测试

- **原文**：项目结构树（`cli.py`、`pipeline.py`、`models.py`、`config.py`、`deps.py`、`ingest/`、`audio/`、`segment/`、`asr/`、`summarize/`、`storage/`、`transcript.py`）；“tests/ # 纯逻辑单测（不依赖 ffmpeg/模型）”。
- **位置**：`docs/DESIGN.md:78-99`
- **判定标准**：模块职责与结构树一致；测试为纯逻辑，不依赖 ffmpeg/模型。
- **证据要求**：目录/文件清单；测试运行记录与依赖检查。
- **备注**：结构树未列出 `audio` 的接口文件，与 D-08 的“Audio Protocol”冲突（`DR-01`）。

## 三、里程碑与验收

### D-13 M1 内核

- **原文**：“M1 内核 | pipeline 四阶段 + 重叠分块 + FunASR + 断点续跑 | B 站测试视频重跑，600s 边界‘记录’二字完整保留”
- **位置**：`docs/DESIGN.md:105`
- **判定标准**：
  1. pipeline 阶段（“四阶段”的具体阶段需设计澄清，见 `DR-03`）可端到端运行；
  2. 重叠分块生效；
  3. FunASR 本地后端可用；
  4. 断点续跑可验证；
  5. 验收：B 站测试视频重跑，600s 边界“记录”二字完整保留。
- **证据要求**：测试视频 URL 或本地 fixture；完整命令；`job.json`/`run.json`；`transcript.txt` 在 590–610s 的片段；重跑前后对比；环境版本。
- **适用**：Gate A（M1 验收）。当前 R1 未提供，登记 `AC-01`。

### D-14 M2 摘要

- **原文**：“M2 摘要 | OpenAI 兼容 summarizer + map-reduce + 模板 | 同视频产出六段式 summary.md（LLM 配置届时指定）”
- **位置**：`docs/DESIGN.md:106`
- **判定标准**：OpenAI 兼容调用；map-reduce；六段式；模板可替换；同视频验收。
- **证据要求**：真实调用记录（脱敏）、`summary.md`、模板、六段齐全的核对。
- **适用**：Gate C/Gate A（M2）。

### D-15 M3 CLI

- **原文**：“M3 CLI | typer 命令完善 + 配置文件 + 环境自检自愈 | `v2s run` 一条命令端到端”
- **位置**：`docs/DESIGN.md:107`
- **判定标准**：typer 命令完整；配置文件生效；环境自检/自愈有定义并可验证；`v2s run` 一条命令跑通。
- **证据要求**：命令清单、配置样例、缺依赖场景的自检/修复记录、端到端日志。
- **适用**：Gate C/Gate A（M3）。

### D-16 M4 服务

- **原文**：“M4 服务 | FastAPI + SSE + 无构建 Web 页 | 浏览器提交任务、看进度、读结果”
- **位置**：`docs/DESIGN.md:108`
- **判定标准**：FastAPI；SSE；无构建静态页；浏览器可提交/看进度/读结果。
- **证据要求**：路由、SSE 事件流、浏览器操作记录/截图、结果文件。
- **适用**：Gate C/Gate A（M4）。

## 四、风险与依赖约束

### D-17 已知风险

- **原文**：“依赖体积：torch+funasr 约 2GB，不走 pip 硬依赖；沿用‘独立缓存 venv + 首次运行引导安装’思路（当前复用 `~/.cache/video-to-summary/venv`，M3 产品化为自带 bootstrap）”；“长文摘要：1 小时视频约 1 万字可直进上下文；更长走 map-reduce”；“双平台：ffmpeg/yt-dlp 下载逻辑已在 Windows 验证，macOS 路径待重测”。
- **位置**：`docs/DESIGN.md:110-114`（具体行 `112-114`）
- **判定标准**：不把 torch/funasr 硬塞进 pip 必装依赖；引导安装路径明确；长文走 map-reduce；Windows 已验证、macOS 未验证需标注。
- **证据要求**：依赖声明、引导脚本/文档、长文用例、平台测试记录。
- **适用**：Gate D、Gate C（M3 重点）、Gate A。

## 五、门禁映射速查

| 条目 | Gate D | Gate C（M1） | Gate A（M1） | 备注 |
|---|---|---|---|---|
| D-01 定位 | 是 | 部分 | 部分 | Web/摘要分别到 M4/M2 |
| D-02 形态 | 是 | 部分 | 部分 | CLI 已有；Web M4 |
| D-03 LLM | 是 | M2 | M2 | 默认留空 |
| D-04 ASR | 是 | 是 | 是 | 仅 FunASR |
| D-05 分块 | 是 | 是 | 是 | 600/5 |
| D-06 项目 | 是 | 是 | — | — |
| D-07 非目标 | 是 | 是 | 是 | 硬约束 |
| D-08 架构 | 是 | 是 | 部分 | 接口数量待澄清 |
| D-09 任务模型 | 是 | 是 | 是 | 续跑语义待澄清 |
| D-10 重叠算法 | 是 | 是 | 是 | 核心 |
| D-11 摘要 | 是 | M2 | M2 | — |
| D-12 结构/测试 | 是 | 是 | 部分 | — |
| D-13 M1 | 是 | — | 是 | 验收证据缺失 |
| D-14 M2 | 是 | — | M2 | — |
| D-15 M3 | 是 | — | M3 | — |
| D-16 M4 | 是 | — | M4 | — |
| D-17 风险 | 是 | 部分 | 部分 | 引导安装缺口 |

> 本索引随 `docs/DESIGN.md` 版本更新；每次更新需在 `docs/review/records/` 留修订说明，并重新冻结基线。
