# videoSummary 设计文档（MVP v0.1）

> 版本：1.18 ｜ 状态：M5-P1 评审修订（超时递增封顶 + 读超时语义收敛；M5-A2 重验中） ｜ 2026-12-07
> 前身：Kimi skill「video-to-summary」（已验证技术链路，本设计为其项目化）
> v1.0 基线：`sha256:2dbf827498d3370269b671f8babc51c1360da15eeb6c70401bbd326ef8a67e2d`
> v1.1 基线：`sha256:b416515c052811f10628f7af5d8c9f71502b30b30734a8c8f952f7e2c1ca71a1`
> v1.2 基线：`sha256:f1a7ecc93db230ec897e4c67bd22261cad317dc085e3a1e2a54bf306bacd940d`
> v1.3 基线：`sha256:7d015657a3ae59a5539ef1788e1071652fbfbc79b5a19fc83dcacb3465da50fa`
> v1.4 基线：`sha256:9b60f2e0fc7188acea72b469b44db96e6051757478082752bb25ceeb8a88bab0`
> v1.5 基线：`sha256:dc613895ff51a19b87cfc6f0b0ff9b6163857849ba88ad95226634e814d6c014`
> v1.6 基线：`sha256:7b09ff12fcbfeb0839e7197a3bd93153fafdcb14cef968ec4bac9d331aeb8af2`
> v1.7 基线：`sha256:161e3918f565e1b5c9cf7957dad0bd43776e9d70b41172d1623cb7533af80218`
> v1.8 基线：`sha256:46d0a008ab5ee14b81a8ee12aaccb93ce8a79984b12c201e75e34ab9daf23292`
> v1.9 基线：`sha256:4f298ed93c08ea467450e72758d55c72e9128b553f9255acace5cc356c311d0d`
> v1.10 基线：`sha256:b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95`
> v1.11 基线：`sha256:3d2df7634f39c7e0d804ce7ce41b7abf69f57499c1c69271205f7929b0d6502b`
> v1.12 基线：`sha256:832e456ecac9ac979909c5771cde1a59bb2bf1766dcb2c7e77ebce10603d0c9b`
> v1.13 基线：`sha256:d3715e0f522e478169fac3e20ded71fdefd0c9bc8d8485f4d2cff6239e6204c6`
> v1.14 基线：`sha256:4341a892de591d5d7ebabacca73c97899f6ac3c8f6c1f26f6623f1ad8153c175`
> v1.15 基线：`sha256:ed0e5f669d80d3cfb1f161948584cd6933b5c1ccd4f9280b63dcab35ec6a5f80`
> v1.16 基线：`sha256:317f8074d943d4d3e6bd4588de8b154019c3bbaf9d995703a43b9fb48fdff031`
> v1.17 基线：`sha256:3f29f42e19ec68d626cbf3470e6a83562a0dfc4b55ea0c4b5862911d5ed5690b`

## 0. 变更说明（依 R-13）

### 0.1 v1.17 → v1.18 变更清单（M5-P1 评审修订，不重开设计门）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.3 | 读超时递增封顶：`min(timeout_seconds × n, 2 × timeout_seconds)`；写明最坏总等待闭式公式（`(1 + 2 × max_retries) × timeout_seconds` + `(2^max_retries − 1)s` 退避，默认配置 ≈ 847s）；connect/write/pool 固定 30s，`timeout_seconds` 语义收敛为「单次请求读超时基准」 | DR-M5-P1-02 / -03 |
| 2 | 验收基线 | 勘误：v1.17 变更了 M5-A1 已验收的 timeout/空内容行为，v1.17 变更清单「M1–M5 已验收行为不回退」的表述不成立；M5-A1 证据降级为「v1.16 历史验收」（见 `docs/review/records/evidence/m5/M5-A1-evidence.STATUS.md`），v1.18 行为由 M5-A2 真实重验补齐 | DR-M5-P1-01 / -04 |

影响分析：封顶仅收紧 v1.17 的无界递增，重试次数、退避节奏、事件 schema 不变；空内容可重试语义自 v1.17 起不变（M5-A2 补真实证据）。受影响代码限 `summarize/openai_compat.py`（新增 `_attempt_timeout` 辅助函数 + `_HttpxTransport` 超时构造）与 `tests/`。来源：`docs/review/records/M5-P1-design-review.md`。

### 0.2 v1.16 → v1.17 变更清单（M5 收口修订：落实 AR-M5-01 与 Gate A Advisory，不重开设计门）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.3 | 持久化错误口径收敛：`job.json.error`/`run.json.error` 与 `stage` 终态事件 detail 只含「状态码 + 错误类型 + 失败定位」；底层 provider 异常原文（如 timeout 的 `The read operation timed out`）只进终端输出与 LLM 调用级事件的 `detail`（仍不含响应体/密钥，解析方以 `error_kind` 为准） | AR-M5-01 |
| 2 | §4.3 | `error_kind` enum 增补 `empty_content`（HTTP 200、结构合法但内容为空 / `finish_reason=length`）；空内容按可重试错误走同一指数退避循环，耗尽后 giveup | Gate A Advisory |
| 3 | §4.3 | 读超时按尝试线性递增：第 n 次尝试（含首次）读超时 = `timeout_seconds` × n——provider 延迟方差大（Gate A 实证 reduce 34.7s ~ >180s）时给后续尝试更长窗口 | Gate A Advisory |

影响分析：三处均为既有行为的收敛/增补，无需求方向变化；M1–M5 已验收行为不回退（重试次数、退避节奏、事件 schema 不变）；受影响代码限 `summarize/openai_compat.py` 与 `tests/`。来源：`docs/review/records/M5-A1-acceptance-review.md` 的 AR-M5-01 与 §5 Advisory。

### 0.3 v1.15 → v1.16 变更清单（M5 Gate C 条件落实，不重开设计门）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.3 | `error_kind` enum 增补 `invalid_response`（HTTP 200 但响应体非法/缺 `choices`/`message`——请求已发生、响应不可用，不归入 transport/timeout/http_*） | CR-M5-05 |

影响分析：契约补枚举值，代码行为已在 `02ef1f7` 落地并经 M5-C2 复核通过，无需求方向变化；M1–M4 已验收行为不变。来源：`docs/review/records/M5-C2-code-review.md` 剩余 Minor 条件；逐条响应见 `docs/review/records/M5-C2-code-response.md`。

### 0.4 v1.14 → v1.15 变更清单（M5-R2 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.1 / §4.3 | 定义事件模型与桥接：事件为结构化 dict；pipeline 内设唯一出口 EventSink（补 `v/ts/run_id/seq` → `event_writer(event)` 落盘 → `detail` 转发 `on_event`）；`event_writer`/`event_hook` 签名写死；**生产默认路径自动接线**（默认构造 summarizer 时自动注入 `event_hook`）；新增 `run_pipeline(..., llm_transport=None, llm_sleep_fn=None)` 仅供验收走生产默认构造路径 | DR-M5-08 |
| 2 | §4.1 / §4.3 / §6.5A | 异常纪律：`event_hook`/`event_writer` 一切异常调用处吞掉；hook 可重入、EventSink 加锁；schema 必填加 `seq`（run_id 内单调递增，并发排序依据） | DR-M5-09 |
| 3 | §4.1 / §6.5A | 写死失败终态路径：pipeline `except` 在 `set_stage(FAILED)` 后经 EventSink 发 `stage=failed`（error 脱敏口径）；A1 断言 failed 终态行 | DR-M5-10 |

影响分析：仅补 M5 的事件桥接与默认路径接线，无需求方向变化；`on_event` 签名与 SSE 契约不变；M1–M4 已验收行为不变；受影响代码模块同 v1.13 清单。逐条响应见 `docs/review/records/M5-R2-design-response.md`。

### 0.5 v1.13 → v1.14 变更清单（M5-R1 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.3 / §6.5A | 注入层级改为 `transport`（HTTP 层）+ `sleep_fn`：重试循环留在生产代码，A2/A3 走生产重试路径；`chat_fn` 明确为无重试纯逻辑缝 | DR-M5-01 |
| 2 | §4.1 | events.log 改为版本化结构化 schema（`v`/`run_id`/`event_type`/顶层 LLM 字段）；`run_id` 区分 run/resume 执行边界；`detail` 仅为人类可读 | DR-M5-02 |
| 3 | §4.3 / §6.5 | LLM 事件增加 `kind: map\|reduce`；reduce 的 slice 字段为 null；失败定位区分「片 i/N」与「reduce 阶段」；验收补 reduce 用例 | DR-M5-03 |
| 4 | §4.3 / §6.5A | 错误脱敏口径：持久化错误文本只含状态码+错误类型+失败定位，一律不含响应体（移除 4xx 的 `resp.text` 截断）；补哨兵字符串用例 | DR-M5-04 |
| 5 | §4.3 | `Retry-After` 支持秒数 + HTTP-date（RFC 9110）；`elapsed_s` 定义为单次请求耗时（不含退避），退避秒数单列 `wait_s` | DR-M5-05 |
| 6 | §4.1 / §4.3 / §6.5A | 定义 `event_writer` / `sleep_fn` 注入缝（pipeline/构造参数），验收走该缝，禁止 monkeypatch | DR-M5-06 |
| 7 | §4.1 / §6.5A | 崩溃半行容错：写入每行一次追加，读取方跳过不可解析行 | DR-M5-07 |

影响分析：仅修订 M5 增量的 schema、注入缝与脱敏口径，无需求方向变化；M1–M4 已验收行为不变；受影响代码模块同 v1.13 清单（`pipeline.py` / `summarize/openai_compat.py` / `config.py` / `tests/`），`storage/jobs.py`、`web/` 不变。逐条响应见 `docs/review/records/M5-R1-design-response.md`。

### 0.6 v1.12 → v1.13 变更清单（M5 设计增量：可观测性与鲁棒性）

> 背景（真实故障驱动）：2026-12-07 一个 44 分钟 B 站视频任务（`20261207-170842-5uho`）在摘要阶段因 LLM read timeout 重试耗尽失败。事后产物中只有 `job.json` 的最终 error 字符串，重试过程、失败片定位、各阶段时间线均无记录，只能靠 partial 缓存 mtime 人工反推。本增量补齐可追溯性与摘要鲁棒性。

| # | 章节 | 变更内容 | 对应 |
|---|---|---|---|
| 1 | §2 | 决策表新增 M5 行：events.log 事件落盘、LLM 调用级事件、失败也写 run.json、超时默认值 120s | M5 增量 |
| 2 | §4.1 | 任务目录树新增 `events.log`（JSONL 追加写）与 `run.json`；新增事件日志契约与 run.json 失败语义 | M5 增量 |
| 3 | §4.3 | `timeout_seconds` 默认值 60 → 120；429 尊重 `Retry-After`；新增 LLM 调用级事件契约（每次请求一条）；重试耗尽 error 含失败片定位 | M5 增量 |
| 4 | §4.6 | 注明 events.log 为 SSE 的持久化对应物（Web 任务自动具备，SSE 契约不变） | M5 增量 |
| 5 | §5 | 结构树注释同步（pipeline 事件落盘、summarize 调用级事件） | M5 增量 |
| 6 | §6 | 里程碑表新增 M5 行；新增 §6.5 M5 验收单（A 自动化 + B 真实 LLM） | M5 增量 |

影响分析：新增 M5 可观测性契约，不改 M1–M4 已验收行为——`on_event` 钩子签名不变（终态也发事件、落盘由包装器负责）、SSE 事件类型不变（LLM 事件经 summarizing 的 detail 透出）、续跑契约与缓存键不变（`events.log` 为旁路日志，不参与产物有效性校验）；受影响代码模块 `pipeline.py`（事件持久化包装、终态事件、失败 run.json）、`summarize/openai_compat.py`（event_hook、Retry-After、error 片定位）、`config.py`（超时默认值）、`tests/`（新增用例）；`storage/jobs.py`、`web/` 不变。新增需求的 D-xx 编号由评审方维护需求索引（REQUIREMENTS.md）时分配。

### 0.7 v1.11 → v1.12 变更清单（M4-R1 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.6 命令 | `--host` 仅接受回环地址（127.0.0.1/localhost/::1），非回环拒绝启动（退出码 1 + 原因） | DR-M4-01 |
| 2 | §4.6 REST | `POST /api/jobs` 的 source 限定 http/https URL（Web 面 URL-only，本地文件走 CLI），非法 → 400 | DR-M4-05 |
| 3 | §4.6 REST | `resume` 补 done 分支：`done + summarize=true + summary 缺/失效` → 重新入队仅跑 summarize（M2 补摘要路径）；`{id}` 路由加正则 + 路径包含校验，非法 → 404 | DR-M4-03 / DR-M4-06 |
| 4 | §4.6 SSE | 快照/订阅竞态闭合：同一把 per-job 锁内「先注册订阅、再生成快照」，事件不丢、允许重复（客户端幂等渲染） | DR-M4-04 |
| 5 | §4.6 SSE/静态页 | 静态页收到 done/failed 必须 `eventSource.close()`；不可信文本只用 `textContent`（摘要不转 HTML），源码不得出现 innerHTML 拼接 | DR-M4-02 / DR-M4-07 |
| 6 | §6.4 | A 用例补：非回环 host 拒绝、非 URL source 400、非法 id 404、done 缺摘要 resume、snapshot 竞态不丢事件、静态页 close()/无 innerHTML；B 注明仅回环验收、终态后无重复连接 | DR-M4-01~07 |

影响分析：均为 M4 增量（§4.6/§6.4）内部修订；M1–M3 已验收行为不变；§2 决策方向不变（仅回环、无认证、单 Worker 串行）。

### 0.8 v1.10 → v1.11 变更清单（M4 设计增量）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §2 | 决策表新增 M4 行：服务形态（FastAPI + SSE + 单 Worker）、jobs 根与重启恢复语义、无构建静态页、仅回环监听 | M4 增量 / D-16 |
| 2 | §4.1 | Web 任务模型补交叉引用：重启恢复语义指向 §4.6 | M4 增量 |
| 3 | §4.5 | 命令清单新增 `v2s serve`（M4 落地） | M4 增量 |
| 4 | §4.6（新增） | Web 服务契约：serve 命令、jobs 根与 job_id、REST API、SSE 事件契约、JobRunner 单 Worker、重启恢复、静态页、注入缝 | M4 增量 / D-16 |
| 5 | §5 | 结构树新增 `web/`（FastAPI 应用 + JobRunner + 静态页 package data） | M4 增量 |
| 6 | §6.4 | M4 验收单重写为 A（自动化：API/SSE/串行/重启恢复/失败路径，注入 fake pipeline）+ B（人工：真实 serve + 浏览器提交 URL） | M4 增量 / D-16 |

影响分析：新增 M4 的 Web 服务契约；不改变 M1–M3 已验收行为（CLI/内核/环境契约不变，`run_pipeline` 作为唯一内核被服务层复用）；受影响代码模块为新增 `web/` 包、`cli.py`（serve 命令）、`pyproject.toml`（fastapi/uvicorn 依赖与静态页 package data）；D-16 落地，其余 D-xx 不变。

### 0.9 v1.9 → v1.10 变更清单（M3-R2 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §6.3B 场景② | 写明解释器前提：全场景在**选定解释器**（§7.1 顺序解析、具备 funasr）下执行，命令经 `<选定解释器> -m videosummary.cli …`（或该 venv 内 `v2s` 入口）；doctor 与 run 同一解释器口径，消除「干净 venv 缺 funasr → run 必 fail fast」矛盾 | DR-M3-08 |
| 2 | §4.5 | 澄清 doctor 退出码按**选定解释器**口径判定；当前解释器缺 funasr 而选定解释器具备时，funasr 项记 OK 并附「run/resume 需用重启命令」提示 | DR-M3-08 |
| 3 | §4.5 / §6.3A | LLM 配置定为**可选/非阻断**：未配置不计入缺失项、不影响退出码；A 新增第 8 条用例 | DR-M3-09 |
| 4 | §6.3B 场景① | doctor 的 funasr 项按选定解释器口径条件化描述；写明 doctor exit 2（funasr 缺失时）为**预期状态**，验收步骤逐条独立执行、不用 `&&` 串联 | DR-M3-10 |

影响分析：仅澄清 M3 验收场景的解释器口径与 doctor 退出码语义，沿用 DR-M3-03 已定的「fail fast + 重启命令、不跨解释器转发」契约，无需求方向变化；受影响代码模块不变（doctor 报告文案细化）；M1/M2 已验收行为不变。

### 0.10 v1.8 → v1.9 变更清单（M3-R1 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §6.3B | 验收命令补 `v2s run` 端到端场景（本地 fixture → exit 0 + 产物齐全） | DR-M3-01 |
| 2 | §4.5 | `--fix` 下载契约：制品清单文件（URL/版本/sha256/平台）、临时文件 + 校验 + `os.replace`、失败清理、幂等、离线/HTTP 错误退出码；真实下载验收限 Windows，其余平台 fake downloader | DR-M3-02 / DR-M3-06 |
| 3 | §4.5 | funasr/torch 检测口径：doctor 报告选定解释器并按 §7.1 顺序逐候选子进程探测；run/resume 同一选择，缺 funasr 时给出“用选定解释器重启”的可执行命令 | DR-M3-03 |
| 4 | §4.5 / §6.3B | 启动自检按“本次实际执行的阶段集”判定所需工具；纯补摘要不查 funasr/ffmpeg；§6.3B 拆两个场景（干净 venv 保留工具 / 清缓存 + --fix） | DR-M3-04 |
| 5 | §7.1 | 工具环境变量定名：`VIDEOSUMMARY_FFMPEG` / `VIDEOSUMMARY_FFPROBE` / `VIDEOSUMMARY_YTDLP`（空串视为未设置） | DR-M3-05 |
| 6 | §5 | 结构树 `cli.py` 注释改为 `run / resume / doctor`（serve 标注 M4） | DR-M3-07 |

影响分析：仅收紧 M3 契约与验收可执行性，无需求方向变化；D-15/D-17 语义收紧；受影响代码模块增加 `deps.py`（下载器/解释器探测）、`cli.py`（doctor）；M1/M2 已验收行为不变。

### 0.11 v1.7 → v1.8 变更清单（M3 设计增量）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §2 | 决策表新增 M3 行：CLI 完善形态（`doctor` 自检命令）与打包契约（prompts 随包安装） | M3 增量 / AR-M2-01 / CR-M2-01 |
| 2 | §4.3 模板契约 | 模板目录解析顺序定案：`VIDEOSUMMARY_PROMPTS_DIR` → 包内 `videosummary/prompts/`（importlib.resources）→ 仓库根 `prompts/`（开发兼容回退） | AR-M2-01 / CR-M2-01 |
| 3 | §4.5（新增） | CLI 契约：`run` / `resume` / `doctor [--fix]` 的行为、退出码语义、启动轻量自检 | M3 增量（落实 §7.1 环境契约的 CLI 面） |
| 4 | §5 | 结构树：`prompts/` 移入包内 `src/videosummary/prompts/`（package data）；仓库根 `prompts/` 标注为开发期回退 | AR-M2-01 / CR-M2-01 |
| 5 | §6.3 | M3 验收单重写为 A（自动化：检测顺序/包数据/CLI smoke）+ B（人工：干净 venv 安装 + `v2s` 入口复跑 M2 B） | M3 增量 / AR-M2-01 |

影响分析：新增 M3 的 CLI 与打包契约，并落实 M2 留项（AR-M2-01、CR-M2-01 打包侧）；不改变 M1/M2 已验收的运行时行为；受影响代码模块 `cli.py`（doctor 命令）、`deps.py`（检测/自愈）、`summarize/openai_compat.py`（模板解析顺序）、`pyproject.toml`（package data）、`prompts/`（迁移）；D-12（结构）、D-17（环境契约）语义扩展，其余 D-xx 不变。

### 0.12 v1.6 → v1.7 变更清单（M2 Gate C 条件落实，不重开设计门）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.3 并发模型 | 澄清失败路径语义：排队片取消、**在飞片执行完并正常落盘**（partial 有效可复用）；“作废”仅限进程终止场景 | CR-M2-02 |

影响分析：仅措辞澄清，与 v1.4 以来的 partial 复用契约一致；代码按此实现（`shutdown(wait=True, cancel_futures=True)`）。其余 4 个 Gate C 条件（CR-M2-01/03/04/05）为实现层修补，无设计语义变化。

### 0.13 v1.5 → v1.6 变更清单（Gate C 条件落实，不重开设计门）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §6.2A 输入 | M2 fixture 入口三选一定案为**选项③**：由 mock ASR 在信任区内产生 120 句 × 约 110 字符的长 transcript，走完整 `run_pipeline`（不新增“预置 transcript”入口） | DR-M2-11 |
| 2 | §6.2A 第 3 条 | 中断续跑断言显式绑定 M2 fixture：片 0 成功后片 1 抛异常，resume 断言片 0 partial mtime 不变、只补片 1+ | DR-M2-12 |

影响分析：仅明确验收 fixture 的构造入口与第 3 条的 fixture 映射，无任何契约变化；M2 Gate D 结论（v1.5 APPROVED）不受影响。

### 0.14 v1.4 → v1.5 变更清单（M2-R2 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §6.2A | 新增 M2 专用 fixture 定义（程序生成 ≥12000 字符合成 transcript，≥4 片），并发断言移至该 fixture；M1 fixture 仍用于边界/续跑 | DR-M2-07 |
| 2 | §4.3 | `signature()` 字段补 `language`，与 `summary_key` 口径一致 | DR-M2-08 |
| 3 | §6.2A 第 4 条 | 失效断言拆项：map 模板/model/language/max_tokens → 相关 partial + summary 重算；reduce 模板 → 仅 summary 重算（partial 复用）；base_url → 不重算 | DR-M2-09 |
| 4 | §4.1.1 规则 3 / §6.2A 第 7 条 | 已有摘要任务 `run --no-summary` 重跑：旧 `summary.md`/`summary/` **保留**并明确提示（与孤儿块“不删除”同一纪律）；验收拆分全新/已有两种情形 | DR-M2-10 |

影响分析：仅修补 M2 验收可执行性与缓存键口径，无需求方向变化；D-11/D-14 语义不变（验收方式收紧）；受影响代码模块同 v1.4 清单，另含 `tests/` 新增 M2 fixture 生成器；M1 已验收行为不变。

### 0.15 v1.3 → v1.4 变更清单（M2-R1 评审修订）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §2 / §4.1.1 规则 1 | 写死摘要开关优先级与补摘要入口：`params.summarize=false` 高于“配置即摘要”；`done+summarize=true+缺 summary.md` 的 resume 自动补；`summarize=false` 的 resume 为 no-op | DR-M2-01 |
| 2 | §4.1.1 规则 5 / §4.3 | 统一版本化 `summary_key`（transcript 哈希 + map/reduce 模板哈希 + model + language + 切片参数 + max_tokens），partial 与 `summary.md` 共用；显式声明 `base_url`/api_key 不作失效键 | DR-M2-02 |
| 3 | §4.3 | 恢复 D-11 并行契约：map 片级并行（默认并发 4，`[llm] map_workers` 可配），片级失败边界、按片序合并 | DR-M2-03 |
| 4 | §4.3 / §4.1.1 规则 5 | 原子写与完整性：partial/summary.md 临时文件 + `os.replace`；落盘前校验六段标题与顺序；partial 解析失败视为 miss | DR-M2-04 |
| 5 | §4.3 / §6.2 | 注入 seam：`run_pipeline(..., summarizer=None)`，与 M1 各后端注入方式一致 | DR-M2-05 |
| 6 | §4.1 任务树 | 任务目录树补 `summary/`（partial 缓存 + `summary_key.json`）及孤儿 partial 处理规则 | DR-M2-06（部分接受，§5 为源码树口径不变，见响应文件） |

影响分析：仅收紧 M2 摘要链路契约，无需求方向变化；D-03/D-11/D-14 语义收紧，其余 D-xx 不变；受影响代码模块同 v1.3 清单，另含 `pipeline.py` 的 `summarizer` 注入参数与 CLI 的 `--no-summary` 优先级落实；M1 已验收行为不变。

### 0.16 v1.2 → v1.3 变更清单（M2 设计增量）

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §2 | 决策表新增一行：M2 摘要行为（配置即摘要、未配置跳过、done 可补摘要） | M2 增量 |
| 2 | §4.1.1 规则 1 | “done 且缺 summary.md 可补摘要”从“M2 起生效”落地为正式契约，含未配置时的 no-op 语义 | M2 增量 |
| 3 | §4.1.1 规则 5 | 新增 `summary/` 产物的复用/失效条件（片级 partial 缓存 + 整篇失效条件） | M2 增量 |
| 4 | §4.3 | 展开为完整摘要契约：Summarizer Protocol、LLM 配置契约（含密钥不落盘）、失败/重试语义、片级缓存键、脱敏规则 | M2 增量 |
| 5 | §5 | 结构树补 `prompts/`（jinja2 模板目录） | M2 增量 |
| 6 | §6.2 | M2 验收单重写为 A（自动化 mock LLM）+ B（真实 LLM 人工验收） | M2 增量 |

影响分析：仅新增 M2 摘要链路契约，不改变 M1 已验收的五阶段内核与续跑语义；受影响代码模块 `summarize/base.py`（新增 Protocol）、`summarize/openai_compat.py`（实现）、`pipeline.py`（summarize 阶段编排与补摘要入口）、`config.py`（`[llm]` 表与环境变量）、`prompts/`（新增模板）、`storage/jobs.py`（不改动，params 沿用 `summarize` 字段）；D-11（六段式）、D-14（M2 验收单）语义收紧为可自动化判定，其余 D-xx 不变。M1 已验收产物不受影响（v1.2 行为全部保留）。

### 0.17 v1.1 → v1.2 变更清单

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §4.1.1 规则 4 | 写死优先级：级联失效高于缓存复用；实现手段为内容哈希（源音频哈希入 sidecar、块内容哈希入 ASR 缓存键） | DR-09 |
| 2 | §4.1.1 规则 5 | sidecar 口径写死：记录源音频时长 + 源音频内容哈希 + **块自身可解码时长**；复用前 probe 块自身校验 | DR-09 |

影响分析：仅澄清 §4.1.1 的规则优先级与字段口径，不改变 R1 已确认的续跑目标；受影响代码模块 `segment/fixed_overlap.py`（sidecar 字段与校验）、`asr/funasr_local.py`（缓存键纳入块内容哈希）、`audio/ffmpeg.py`（内容哈希工具）；无 D-xx 语义变化。

### 0.18 v1.0 → v1.1 变更清单

| # | 章节 | 变更内容 | 对应 Finding |
|---|---|---|---|
| 1 | §2 | 决策表新增三行：接口清单（五个 Protocol）、任务目录契约、M1 摘要行为 | DR-01 / DR-03 / DR-04 |
| 2 | §4 架构图 | “四个 Protocol”改为五个：Ingest / Audio / Segmenter / ASR / Summarizer；Pipeline 标注改为“五阶段（summarize 在 M1 为跳过桩）” | DR-01 / DR-03 |
| 3 | §4.1 | 任务目录契约：`jobs/<job_id>/` 抽象为“任务目录”，明确 CLI `-o` 语义、job_id 规则、服务 jobs 根；job.json 增加 `params` 字段 | DR-02 / DR-04 |
| 4 | §4.1.1 | 新增“续跑契约”小节：可续跑状态集、参数持久化与复用规则、产物失效条件、恢复语义 | DR-02 |
| 5 | §4.2 | Segmenter 契约补全：`plan / materialize / merge / signature` 四方法；sidecar 元数据写入分块产物契约 | DR-01 |
| 6 | §4.3 | 六段式字段清单与空值规则；切片单位（字符数、句边界、保留时间戳）；`prompts/` 模板变量契约 | DR-08 |
| 7 | §4.4 | 新增“输出与时间戳格式”：秒级向下截断、txt/json 双格式口径 | DR-06 |
| 8 | §5 | 结构树同步：补 `audio/base.py`、`docs/`；`storage/` 职责描述对齐任务目录契约 | DR-01 / DR-04 |
| 9 | §6 | M1 内容改为“五阶段内核”；四个里程碑全部补“输入→命令→期望→判定”验收单 | DR-03 / DR-05 |
| 10 | §7 | 风险条 1 展开为 M3 环境契约：检测顺序、自愈动作、失败提示、目录关系 | DR-07 |

### 0.19 v1.0 → v1.1 影响分析

- **受影响 D-xx**：D-08（接口清单明确为五个）、D-09（任务模型补续跑契约）、D-11（六段式与切片定义）、D-13（M1 范围与验收单）、D-14（M2 验收单）、D-17（环境契约）。均为澄清与收紧，无需求方向变化；D-01–D-07、D-10、D-12、D-15、D-16 语义不变。
- **受影响代码模块**：`storage/jobs.py`（params 持久化）、`pipeline.py`（续跑起点检测、source 冲突 fail fast、M1 摘要跳过）、`segment/base.py`（契约补全）、`segment/fixed_overlap.py`（sidecar 校验）、`asr/funasr_local.py`（回退段夹取信任区）、`audio/base.py`（新增 Audio Protocol）、`ingest/ytdlp.py`（临时文件排除与校验）、`config.py`（tomli 回退）、`cli.py`（resume 读 params）、`README.md`（摘要行为表述）。
- **受影响验收标准**：M1–M4 验收标准全部重写为可复现验收单（§6）；M1 的“B 站测试视频”验收保留为人工验收单，自动化部分改为合成 fixture + mock ASR。

## 1. 定位

一条命令 / 一个网页，把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 结构化摘要**。
转写全程本地（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 LLM API。

## 2. 已确认的决策

| 决策点 | 结论 |
|---|---|
| 交付形态 | **CLI + 本地 Web 服务**（同一内核，两个平级前端） |
| 摘要 LLM | **OpenAI 兼容接口**（base_url / api_key / model 全可配；默认留空，测试时指定） |
| ASR 后端 | **仅 FunASR 本地**（接口抽象照留，便于以后扩展） |
| 分块边界 | **重叠分块**（600s 块 + 5s 重叠带，合并丢弃边缘） |
| 项目名 / 位置 | videoSummary / `D:\kimi\Workspaces\videoSummary` |
| 接口清单（v1.1） | **五个 Protocol：Ingest / Audio / Segmenter / ASR / Summarizer** |
| 任务目录（v1.1） | **CLI `-o` 即任务目录本身**（job_id = 目录名）；Web 服务用固定 jobs 根 + 生成 job_id |
| M1 摘要行为（v1.1） | **M1 一律跳过摘要并明确提示**（无论 LLM 是否配置），摘要实现属 M2 |
| M2 摘要行为（v1.4，DR-M2-01） | **配置 LLM 且未 `--no-summary` 即执行摘要**（`params.summarize=false` 优先级最高，覆盖“配置即摘要”）；未配置则跳过并明确提示（stage 仍 `done`）；`done + summarize=true + 缺 summary.md` 的任务 `resume` 自动补摘要；`summarize=false` 的任务 `resume` 为 no-op（要补摘要须用 `run` 同源重跑并开启摘要，按 §4.1.1 规则 3 更新 params） |
| M3 CLI/打包（v1.8） | **CLI 三个命令：`run` / `resume` / `doctor`**（`serve` 留 M4）；**prompts 模板随包安装**（`src/videosummary/prompts/` 登记 package data），安装后 `v2s` 入口开箱可用（AR-M2-01 / CR-M2-01 留项落地） |
| M4 服务（v1.11） | **FastAPI + uvicorn 为 pip 硬依赖；REST + SSE（快照回放 + 阶段/进度/终态事件）；JobRunner 单 Worker FIFO 串行（ASR 吃满 CPU）；jobs 根 `~/.videosummary/jobs/`，job_id = 时间戳 + 随机 4 位；重启扫描恢复（非终态 → failed 可 resume，不自动重跑）；无构建单文件静态页；默认仅回环监听、无认证**（多用户/多并发属 §3 Non-goals） |
| M5 可观测性（v1.13；v1.14 修订） | **任务目录持久化事件日志 `events.log`（JSONL 版本化 schema v1，`run_id` 区分执行）：pipeline 的 `on_event` 全量落盘（含终态），LLM 每次请求（含每次重试、map 与 reduce）一条结构化调用级事件；日志为旁路，写失败不影响主流程；api_key/响应头/响应体永不入日志。****失败也写 `run.json`（status/failed_stage/error）。****LLM `timeout_seconds` 默认 120s；429 尊重 `Retry-After`（秒数与 HTTP-date）。** |

## 3. Non-goals（v0.1 明确不做）

Web 多用户、GPU 加速、说话人分离、字幕导出（SRT/VTT）、翻译、云 ASR 后端、任务多并发。

## 4. 架构

```text
┌──────────────────┬──────────────────┐
│  CLI（typer）     │  Web UI（无构建    │   ← 两个前端平级
│                  │  静态页 + fetch）  │
├──────────────────┴──────────────────┤
│  FastAPI 层：REST + SSE 进度推送      │   ← M4
├─────────────────────────────────────┤
│  JobRunner：任务状态机 + 单 Worker    │   ← M4
├─────────────────────────────────────┤
│  Pipeline 内核：ingest → normalize → │   ← M1（五阶段；
│  segment(重叠) → transcribe → summarize│     summarize 为跳过桩）
├────────┬────────┬────────┬─────────┬──────────┤
│ Ingest │ Audio  │Segmenter│  ASR   │Summarizer│   ← 五个 Protocol 接口
│ 接口   │ 接口   │ 接口    │  接口  │ 接口      │
└────────┴────────┴────────┴─────────┴──────────┘
```

### 4.1 任务模型（文件系统即数据库）

**任务目录契约（v1.1，DR-04）**：设计上的一切 `jobs/<job_id>/` 均指“任务目录”——一个包含 `job.json` 的目录。

- **CLI**：`-o/--output` 指向**任务目录本身**；`job_id` = 目录名。CLI 不扫描任何 jobs 根。
- **Web 服务（M4）**：使用固定 jobs 根（默认 `~/.videosummary/jobs/`，配置文件可改），每个任务为 `<jobs根>/<job_id>/`；`job_id` = `<yyyymmdd-hhmmss>-<随机4位>`。服务重启后扫描 jobs 根恢复任务（恢复语义见 §4.6）。
- CLI 任务目录与服务任务目录布局完全一致，只是父目录来源不同；同一内核不区分两种来源。

```text
<任务目录>/
├── job.json            # 状态机：queued → downloading → normalizing
│                       #   → segmenting → transcribing → summarizing → done/failed
│                       #   原子更新（写临时文件 + os.replace）
│                       #   params：运行参数持久化（见 4.1.1）
├── source/  audio.wav  chunks/  asr/     # 各阶段产物（断点续跑依据）
├── summary/            # M2：片级 partial 缓存 part_XXXX.json + summary_key.json（v1.4）
├── transcript.{txt,json}
├── summary.md
├── run.json            # 运行清单（成功 status=done；失败也写：status=failed + failed_stage + error，v1.13）
└── events.log          # M5：事件时间线（JSONL 追加写，跨 run/resume 累积不复位，v1.13）
```

`job.json` 字段清单：

| 字段 | 含义 |
|---|---|
| `id` | job_id（目录名；服务任务为生成的 id） |
| `source` | 原始输入（URL 或本地路径），创建后不可变 |
| `stage` / `progress` / `error` | 状态机字段 |
| `params` | `chunk_seconds` / `overlap_seconds` / `language` / `hotwords` / `summarize` |
| `created_at` / `updated_at` | UTC ISO 时间戳 |

- Web 进度推送用 SSE（单向、浏览器原生 EventSource、零前端框架）
- Worker 串行执行：ASR 吃满 CPU，排队即可

**事件日志契约（v1.13 新增；v1.14 修订 schema，DR-M5-02/06/07；v1.15 补事件桥接，DR-M5-08~10）**：`<任务目录>/events.log` 为 JSONL 追加写文件。**版本化 schema（v=1）**——每行一个 JSON 对象，必填 `{v, ts, run_id, seq, event_type, stage}`，可选 `{detail, kind, slice_index, slice_count, attempt, result, elapsed_s, wait_s, error_kind}`：

- `v`：schema 版本（当前 `1`）；`ts`：UTC ISO 时间戳；`seq`：同一 `run_id` 内单调递增序号（从 1 开始，并发事件的排序依据，DR-M5-09）；
- `run_id`：每次 `run`/`resume` 执行生成一个（`<yyyymmdd-hhmmss>-<随机4位>`，与 job_id 同式），同一次执行内所有事件共享——跨执行累积的事件靠它区分边界（DR-M5-02）；
- `event_type`：`stage`（阶段/进度/终态，来自 `on_event`）| `llm`（§4.3 调用级事件）；
- `stage` / `detail`：与 `on_event` 参数同义；`detail` 仅为人类可读文本，**解析方不得依赖其文案**；
- LLM 事件的结构化字段（`kind`/`slice_index`/`slice_count`/`attempt`/`result`/`elapsed_s`/`wait_s`/`error_kind`）为**顶层字段**，契约见 §4.3。

**事件模型与桥接（v1.15，DR-M5-08/10）**：事件为结构化 dict（schema 见上）。pipeline 内部设唯一出口 **EventSink**：补齐 `v/ts/run_id/seq` → 调 `event_writer(event)` 落盘 → 把 `detail`（如有）转发给 `on_event`（CLI/SSE 透出；`on_event` 签名 `(stage, detail)` 不变，SSE 契约不变）。CLI 与 Web 两个前端自动共享。`event_writer(event: dict) -> None` 收**结构化事件**，默认实现追加写 `events.log`；map 并发下 EventSink 内部加锁，**每行一次追加写**（尽力保证单行原子性）。**生产默认路径接线（DR-M5-08）**：`run_pipeline` 默认构造 `OpenAICompatSummarizer` 时**自动注入 `event_hook`**（连到 EventSink），CLI/Web 零改动即获得 LLM 事件；为让验收走生产默认构造路径，`run_pipeline(..., llm_transport=None, llm_sleep_fn=None)` 仅在默认构造 summarizer 时透传（显式注入 `summarizer` 时忽略）。**失败终态（DR-M5-10）**：pipeline 的 `except` 分支在 `set_stage(FAILED)` 后统一经 EventSink 发 `stage=failed` 事件（error 用 §4.3 脱敏口径）；成功终态 `done` 同样经 EventSink。**异常纪律（DR-M5-09）**：`event_hook`/`event_writer` 的一切异常均在调用处吞掉（旁路，绝不影响主流程）；`event_hook` 会被 map 工作线程并发调用，实现须可重入。**注入缝（DR-M5-06）**：`run_pipeline(..., event_writer=None)`——测试可注入失败 writer 验证旁路纪律，与 M1–M4 注入纪律一致（禁止 monkeypatch）。纪律：

- **旁路**：日志写入失败只吞掉（不传播异常），绝不影响主流程；
- **append-only**：跨 `run`/`resume` 累积，不复位、不轮转（单次运行事件量级为数十条）；
- **崩溃容错（DR-M5-07）**：进程崩溃可能留下末尾半行；读取方须跳过任何不可解析行（含末尾半行），不得因此失败；
- **不参与续跑**：`events.log` 不是产物校验对象，不影响 §4.1.1 的任何复用/失效判定；
- **脱敏（DR-M5-04）**：api_key、请求/响应头、**响应体**永不入日志；落盘的 `detail`/`error` 一律使用 §4.3 的持久化口径错误文本。

**运行清单 `run.json`（v1.13 补失败语义）**：成功时写现有元数据清单并补 `status="done"`；**失败时也写**：`status="failed"` + `failed_stage` + `error`（含 §4.3 的失败片定位）+ 已收集到的元数据（失败早于元数据收集时从简）。成败均为原子写（临时文件 + `os.replace`）；api_key 永不落盘。

#### 4.1.1 续跑契约（v1.1 新增，DR-02）

1. **可续跑状态集**：非终态（`queued`…`summarizing`）与 `failed` 可续跑；`done` 且产物齐全时 `resume` 为 no-op，直接报告产物位置。**补摘要契约（v1.4，DR-M2-01）**：`done + params.summarize=true + 缺 summary.md` → `resume` 自动补摘要（只执行 summarize 阶段）；`done + params.summarize=false` → `resume` 仍为 no-op，提示“可用 `run` 同源重跑并开启摘要”（按规则 3 更新 params，不新增 resume 命令行开关）。
2. **参数持久化**：首次 `run` 把 `params` 写入 `job.json`；`resume` 一律使用 `job.json` 的 `params`，不接受命令行覆盖（要改参数请用 `run` 重跑该目录）。
3. **`run` 复用已有任务目录**：`source` 相同 → 以本次 CLI 参数为准更新 `params`，下游产物按签名机制自动失效重建；`source` 不同 → **fail fast** 报错退出，不得静默混用。**摘要关闭时的旧产物（v1.5，DR-M2-10）**：新 `params.summarize=false` 而目录已有 `summary.md`/`summary/` → 旧摘要产物**保留**（与孤儿块“不删除”同一纪律），并在输出中明确提示“已关闭摘要，旧摘要仍保留在任务目录”。
4. **恢复语义**：“从最后完成的阶段恢复”= 启动时逐阶段校验产物有效性，跳过仍有效的阶段，从第一个失效阶段继续；一旦某阶段失效，其下游阶段强制重跑（级联失效）。`job.json` 的 `stage` 只随**实际执行**的阶段推进，不因复用产物而回退。**优先级（v1.2，DR-09）**：规则 4 高于规则 5 的缓存复用——上游失效/重切时，下游缓存必须失效或强制重跑；实现上以内容哈希保证（sidecar 记录源音频内容哈希、ASR 缓存键纳入块内容哈希），内容变化即自动失效。
5. **产物复用/失效条件**：
   - `source/`：媒体文件存在且 `ffprobe` 可探测时长 → 复用；临时后缀（`.part`/`.ytdl`/`.tmp`）不视为产物；校验失败删除重下。
   - `audio.wav`：存在且可探测时长 > 0 → 复用；probe 异常视为失效并重做归一化；归一化写临时文件后 `os.replace`，不留半写产物。
   - `chunks/`：每块附带 sidecar `chunk_XXXX.json`，记录 segmenter 签名、`window_start/end`、**源音频时长**、**源音频内容哈希**、**块自身可解码时长**（v1.2 口径，DR-09）；复用前 probe 块自身，时长与 sidecar 一致且与窗口长度吻合；任一不匹配 → 重切该块（`-y` 覆盖），孤儿块文件不参与合并。
   - `asr/`：缓存签名（backend / model / language / hotwords / segmenter 签名）**+ 块内容哈希**一致 → 复用；否则重转该块（v1.2，DR-09）。
   - `transcript.{txt,json}`：由上游产物重建，不作为续跑依据。
   - `summary/`（v1.4，DR-M2-02/04/06）：统一版本化 **`summary_key`** = transcript.json 内容哈希 + map 模板哈希 + reduce 模板哈希 + model + language + 切片参数 + `max_tokens`（及未来显式列出的 LLM 输出参数），落盘于 `summary/summary_key.json`；**`base_url` 与 `api_key` 显式不作失效键**（换端点/换密钥复用旧摘要）。片级 partial `summary/part_XXXX.json` 缓存键 = 片内容哈希 + summary_key 的 map 相关字段（map 模板哈希 + model + language + max_tokens）；键一致且 JSON 可解析、字段齐全 → 复用（mtime 不变），否则重算该片。任一 partial 重算或 summary_key 的 reduce 相关字段（reduce 模板哈希）变化 ⇒ `summary.md` 强制重算；`summary.md` 缺六个二级标题或顺序不符 ⇒ 视为失效重算 reduce。级联失效优先级同规则 4：transcript 重建 ⇒ summary 全部重算。孤儿/键不匹配的 partial 不参与 reduce，无需删除。

### 4.2 重叠分块算法（边界损伤修复）

```text
块 i 名义区间: [i×600, (i+1)×600)
块 i 切出窗口: 名义区间向两侧各扩 5s（首尾块只扩一侧）
块 i 信任区:   名义区间本身
合并规则:     句段全局起点落在信任区内才采用
             → 跨界句在它"开始"的那一块里有完整音频，识别完整
             → 下一块边缘的残缺版本被信任区过滤丢弃
代价:         识别量增加 ≈ 2×5s/600s ≈ 1.7%
```

**Segmenter 接口契约（v1.1，DR-01）**：`Segmenter` Protocol 包含四个方法——

- `plan(duration) -> list[ChunkPlan]`：纯逻辑分块计划；
- `materialize(audio, plans, out_dir) -> list[Path]`：切块落盘，逐块 sidecar 校验，幂等；
- `merge(plans, results) -> list[Segment]`：合并到全局时间轴并按信任区过滤；
- `signature() -> dict`：分块器签名（策略名 + 参数），用于 chunks sidecar 与 ASR 缓存键。

v0.3 的 VAD 感知切分（静音点下刀）作为另一个 Segmenter 实现接入，不动主干。

**ASR 无句级时间戳的回退（v1.1，配合 CR-04）**：后端返回文本但无 `sentence_info` 时，回退段的时间必须**夹取到该块信任区**（起点 = `trust_start`，终点 = `trust_end`），保证合并时不被信任区过滤丢弃。

### 4.3 摘要 map-reduce（M2）

逐字稿按时间窗切片 → 各片**并行**摘要（map，并发模型见下）→ 合并成六段式结构化摘要（reduce）→ 模板放在 `prompts/`（jinja2，可替换）。LLM 未配置时跳过摘要并明确提示；**M1 阶段无论是否配置都跳过**（§2）。

**切片规则（v1.1，DR-08）**：以 `transcript.json` 的句段为单位累积，纯文本字符数约 3000 字符/片；切片在句边界断开，不截断句子；片内每句保留 `[HH:MM:SS]` 时间戳。

**六段式字段（v1.1，DR-08）**——`summary.md` 按固定顺序包含六个二级标题：

1. `## 概览`：一段话——主题、背景、结论。
2. `## 要点`：3–7 条核心要点（无序列表）。
3. `## 脉络`：按时间顺序的内容结构，条目带时间段标注（如 `[00:12:30]`）。
4. `## 细节`：关键数据、人名、术语、论据。
5. `## 观点`：讲者立场、态度与倾向。
6. `## 行动`：可执行的 takeaway / 待办。

空值规则：该段无内容时保留标题，正文写“无”。

**模板契约（v1.1；v1.8 定案解析顺序）**：jinja2 模板；map 模板变量 `{{ chunk_text }}` `{{ chunk_index }}` `{{ chunk_count }}`；reduce 模板变量 `{{ title }}` `{{ partials }}`；每次 LLM 调用前渲染。**模板哈希**：模板文件内容的 sha256（取前 16 位），参与缓存键（见下）。**模板目录解析顺序（v1.8，AR-M2-01/CR-M2-01）**：`VIDEOSUMMARY_PROMPTS_DIR` 环境变量 → 包内 `videosummary/prompts/`（importlib.resources，pip 安装后可用）→ 仓库根 `prompts/`（开发期回退）。

**Summarizer 接口契约（v1.4）**：`Summarizer` Protocol 包含两个方法——

- `summarize(segments, work_dir, *, title=None) -> Path`：对全局句段执行 切片 → map（片级并行，见并发模型）→ reduce（六段式）→ 原子写出 `summary.md` 并返回其路径；幂等，可中断续跑。
- `signature() -> dict`：摘要器签名（backend / model / language / 切片参数 / map 与 reduce 模板哈希 / `max_tokens`），即 §4.1.1 规则 5 的 `summary_key` 摘要侧字段（v1.5 补 `language`，DR-M2-08）。

**注入点（v1.4，DR-M2-05）**：`run_pipeline(..., summarizer=None)`——与 M1 的 `audio_backend`/`segmenter`/`asr_backend` 同一注入方式；`None` 时按配置实例化 `OpenAICompatSummarizer`，未配置则按 §4.3 未配置语义跳过。验收 A 的 mock 经此参数注入，禁止 monkeypatch。

**LLM 配置契约（v1.4）**：

- 配置来源与优先级（高 → 低）：环境变量 `VIDEOSUMMARY_LLM_BASE_URL` / `VIDEOSUMMARY_LLM_API_KEY` / `VIDEOSUMMARY_LLM_MODEL` → `~/.videosummary/config.toml` 的 `[llm]` 表（`base_url` / `api_key` / `model`，可选 `timeout_seconds`（默认 120，v1.13）、`max_retries`（默认 3）、`max_tokens`、`map_workers`（默认 4，1 即串行））。
- **密钥不落盘**：`api_key` 不写入 `job.json` / `run.json` / 任何任务目录产物；CLI 不提供 api_key 参数；日志与证据中密钥仅显示前 4 位 + `***`。
- LLM 连接参数视为环境配置而非任务参数：`job.json` 的 `params` 只记录 `summarize`（bool），不记录 model/base_url；model 名（非密钥）可入 `run.json` 与 partial 缓存键。
- **未配置语义**（三要素缺一即未配置）：`run` 时跳过摘要并明确提示（stage 仍 `done`）；`resume` 补摘要时提示“未配置 LLM，无法补摘要”并保持 `done`，不视为错误。

**失败与重试语义（v1.3；v1.13/v1.14 修订）**：

- 网络错误 / 超时 / 5xx：指数退避重试（1s、2s、4s…，最多 `max_retries` 次）。**429 限流（v1.13；v1.14 补 HTTP-date，DR-M5-05）：尊重响应 `Retry-After` 头，支持秒数与 HTTP-date 两种形式（RFC 9110；解析失败或时间已过期则回退指数退避），封顶 60s；无该头时按同一指数退避。** **读超时按尝试递增、封顶 2×base（v1.18，DR-M5-P1-02/03）**：第 n 次尝试（含首次）的读超时 = min(`timeout_seconds` × n, 2 × `timeout_seconds`)——provider 延迟方差大（Gate A 实证 reduce 34.7s ~ >180s）时给后续尝试更长窗口；封顶保证最坏总等待有界：`(1 + 2 × max_retries) × timeout_seconds`（读超时合计）+ `(2^max_retries − 1)s`（指数退避），默认 120s/3 次重试最坏 ≈ 847s。仅 **read** 阶段按此递增，connect/write/pool 固定 30s；`timeout_seconds` 语义=单次请求**读超时基准**（不再约束 connect/write/pool）。**200 合法结构但空内容（`finish_reason=length` 等）按可重试错误处理**（`error_kind=empty_content`），走同一指数退避循环，耗尽后 giveup（Gate A 4a/4b 实证：同参数空内容重试大概率恢复）。
- 4xx（鉴权、参数错误）：不重试，`stage=failed`，`error` 含 HTTP 状态码与错误类型。
- **错误脱敏口径（v1.14，DR-M5-04；v1.17 收敛，AR-M5-01）**：持久化产物的错误字段（`job.json.error`、`run.json.error`）与 `stage` 终态事件的 `detail` 只含**状态码 + 错误类型 + 失败定位**，**一律不含响应体**；**底层 provider 异常原文**（如 timeout 的 `The read operation timed out`）**只进终端输出与 LLM 调用级事件的 `detail`**——`events.log` 的 LLM 行 `detail` 可含该原文（仍不含响应体/密钥），解析方一律以 `error_kind`/状态码字段为准，不得依赖 `detail` 文案。请求/响应头与 api_key 永不出现。
- 重试耗尽或不可重试错误：`stage=failed`；**`error` 含失败定位与错误类型（v1.13；v1.14 补 reduce，DR-M5-03）——map 失败为「片 i/N」，reduce 失败为「reduce 阶段」**；`resume` 复用已完成 partial，只补未完成片与 reduce。

**LLM 调用级事件（v1.13 新增；v1.14 修订，DR-M5-01/03/04/05）**：

- **注入缝（DR-M5-01/06）**：`OpenAICompatSummarizer(cfg, language, event_hook=None, transport=None, sleep_fn=None)`。`transport` 为可注入 HTTP 层（`transport(method, url, headers, json, timeout) -> 响应（status_code/headers/json()/text）`，默认 httpx 实现）；**重试循环留在生产代码**，fake transport 返回 429/5xx/抛超时即走生产重试路径（验收 A2/A3 的注入层级）；`sleep_fn` 默认 `time.sleep`，验收注入记录实际等待；`chat_fn` 保留为**无重试的纯逻辑缝**（不进重试循环，仅用于六段式/模板等逻辑验收）。`event_hook(event: dict) -> None` 收结构化事件（§4.1 schema 的 LLM 字段），默认 `None` 不发事件；summarizer 调用 hook 时**捕获其一切异常**（旁路纪律，DR-M5-09）；hook 会被 map 工作线程并发调用，实现须可重入/线程安全。
- **事件字段**：每次 LLM 请求结束发一条（成功 / 将重试 / 放弃各一条），作为 `events.log` 的 `event_type="llm"` 行：`{kind: map|reduce, slice_index, slice_count, attempt, result: ok|retry|giveup, elapsed_s, wait_s?, error_kind?}`。`kind="map"` 时 `slice_index/slice_count` 为片定位；**`kind="reduce"` 时两者为 null（DR-M5-03）**——reduce 也是一次 LLM 请求，超时/429 同样逐条可见。`elapsed_s` 为**单次请求耗时**（发出至响应/异常，不含退避等待，DR-M5-05）；`wait_s` 仅 `result=retry` 时给出本次退避秒数；`error_kind` ∈ `timeout` / `http_429` / `http_5xx` / `transport` / `http_4xx` / `invalid_response`（v1.16 增补，CR-M5-05：HTTP 200 但响应体非法/缺字段——请求已发生、响应不可用，不归入 transport）/ `empty_content`（v1.17 增补：HTTP 200、结构合法但内容为空）。
- **透出路径**：事件发给 pipeline 注入的 `event_hook`，由 §4.1 的 EventSink 补 `v/ts/run_id/seq`、落盘 `events.log`、并经 `on_event`（stage=summarizing，`detail` 为单行人类可读文本）透出；Web 端随 SSE 的 summarizing 阶段 detail 自然透出，**不新增 SSE 事件类型**。
- **脱敏（DR-M5-04）**：事件只含错误类型与状态码，**不含响应体与任何请求/响应头**（密钥纪律不变）。

**并发模型（v1.4，DR-M2-03；v1.7 澄清 CR-M2-02）**：map 阶段片级**并行**（恢复 D-11 的“各片并行摘要”）——最大并发数 `map_workers`（默认 4，配置见上）；单片失败按失败与重试语义处理，重试耗尽则整个 summarize 失败（`stage=failed`），已完成片的 partial 已落盘、resume 可复用；partials 汇总**按片序（index 升序）**，与各片完成顺序无关；失败/异常路径下排队片取消、**在飞片执行完并正常落盘**（其 partial 有效，resume 可复用），进程终止时在飞片随进程作废。

**原子写与完整性（v1.4，DR-M2-04）**：partial JSON 与 `summary.md` 均写临时文件后 `os.replace`，不留半写产物（与 M1 `audio.wav` 同一纪律）；`summary.md` 落盘前校验六个二级标题齐全且顺序固定（概览/要点/脉络/细节/观点/行动），校验不过不替换旧文件并抛错；resume 时 partial JSON 解析失败或键字段缺失视为未命中重算，`summary.md` 完整性校验失败视为失效（见 §4.1.1 规则 5）。

**片级缓存与续跑（v1.4）**：map 阶段逐片落盘 `summary/part_XXXX.json`（含缓存键与片摘要文本，原子写）；summarize 中断后 resume 时缓存键一致的片直接复用（mtime 不变），只补缺失/失效片；reduce 不缓存（输入齐了才算，成本为单次调用）；失效键统一为 §4.1.1 规则 5 的 `summary_key`。

### 4.4 输出与时间戳格式（v1.1 新增，DR-06）

- **精度口径**：句级时间戳以 `transcript.json` 的浮点秒（全局时间轴）为准；`transcript.txt` 为人读展示，秒级、**向下截断（floor）**，不四舍五入。
- `transcript.txt`：每行 `[HH:MM:SS] 句子`，时间戳为句起点。
- `transcript.json`：`{metadata, segments: [{start, end, text}], text}`；`start`/`end` 为浮点秒、保留原始精度。

### 4.5 CLI 契约（v1.8 新增，v1.9/v1.10 修订，M3）

**命令清单**：`v2s run` / `v2s resume`（已有，语义见 §4.1.1）+ `v2s doctor`（M3 新增）+ `v2s serve`（M4 新增，契约见 §4.6）。

**`v2s doctor [--fix]`——环境自检（落实 §7.1 环境契约）**：

- 逐项检测并报告 OK/缺失：Python 解释器（≥3.10）、ffmpeg/ffprobe、yt-dlp（按 §7.1 检测顺序定位）、funasr/torch（解释器口径见下）、摘要模板（包数据可读）、LLM 配置（仅报告已配置/未配置与 model 名；不打印 api_key，不做连通性调用；**LLM 为可选项：未配置不计入缺失项、不影响退出码**，v1.10 明确 DR-M3-09）。
- **funasr/torch 的解释器口径（v1.9，DR-M3-03）**：doctor 按 §7.1 的解释器顺序（`VIDEOSUMMARY_PYTHON` → `~/.cache/videosummary/venv` → 旧 skill venv → 当前解释器）解析出**选定解释器**并写入报告；对该解释器用子进程 `python -c "import funasr, torch"` 探测（不在 doctor 进程内 import）。`run`/`resume` 使用同一选择逻辑：当前解释器缺 funasr 而选定解释器具备时，fail fast 并给出可执行的重启命令（`<选定解释器> -m videosummary.cli run …`）；M3 不实现跨解释器子进程转发。**doctor 的 funasr 项与退出码按选定解释器口径判定（v1.10 澄清，DR-M3-08）：当前解释器缺 funasr 而选定解释器具备时，funasr 项记 OK，并在报告中附「当前解释器不具备 funasr，run/resume 需使用上述重启命令」提示。**
- 退出码：全部就绪 `0`；有缺失项 `2`。

**`--fix` 下载契约（v1.9，DR-M3-02/06）**：

- **制品清单**：`src/videosummary/tools_manifest.toml`（随包 package data），按平台（windows-amd64 / macos-arm64 / …）给出每个工具的 `{url, version, sha256, size, 归档内路径}`；版本固定，sha256 在 M3 编码时按真实制品填写并经真实下载核对（Gate C 复核）。yt-dlp 用 GitHub 官方 release；ffmpeg Windows 用 gyan.dev release 构建，macOS 用 evermeet.cx 静态构建。
- **下载流程**：下载到临时文件 → 校验 sha256 与 size → 解压/提取目标二进制 → `os.replace` 到 `~/.cache/videosummary/bin`；任一步失败清理临时文件、不覆盖已有可用工具；`--fix` 幂等（已就绪项跳过）。
- **失败语义**：离线/HTTP 错误/sha256 不匹配 → 报告制品、URL、原因与手动下载指引，退出码 `2`；不留半写产物。
- **验收**：Windows 做真实下载验收；其余平台注入 fake downloader 验证流程（成功/失败/幂等三用例）。

**启动轻量自检（v1.9，DR-M3-04）**：`run` / `resume` 先计算**本次实际需要执行的阶段集**（逐阶段产物校验结果），再按阶段集判定所需工具：downloading→yt-dlp；normalizing/segmenting→ffmpeg+ffprobe；transcribing→funasr（按上述解释器口径）；summarizing→无外部依赖。**纯补摘要/全缓存复用不检查 ffmpeg 与 funasr**；产物有效性探测本身需要 ffprobe，ffprobe 缺失即视为对应阶段失效（纳入阶段集）。缺所需工具 → fail fast，输出缺失项 + `v2s doctor --fix` 提示，退出码 `2`，不写任何任务产物。

**退出码约定（v1.8）**：`0` 成功；`1` 一般运行错误（任务 `failed`）；`2` 环境缺失（未创建/未改动任务）。

### 4.6 Web 服务契约（v1.11 新增，M4）

**命令**：`v2s serve [--host 127.0.0.1] [--port 8321] [--jobs-root <目录>]`。**`--host` 仅接受回环地址**（`127.0.0.1` / `localhost` / `::1`）：服务无认证，非回环监听会把任务创建与逐字稿/摘要读取暴露到局域网，非回环值直接拒绝启动（退出码 `1` + 原因；v1.12，DR-M4-01）。无认证（本地单机工具，多用户属 §3 Non-goals）。`fastapi` + `uvicorn` 为 pip 硬依赖（体量小、随包安装；区别于 funasr/torch 的 venv 引导安装），doctor 检测项不变。其余启动失败（端口占用等）退出码 `1`。

**任务模型**：jobs 根默认 `~/.videosummary/jobs/`（`--jobs-root` 优先）；POST 创建任务时生成 `job_id = <yyyymmdd-hhmmss>-<随机4位小写字母数字>`，冲突自动重试；任务目录布局与 CLI 完全一致（§4.1）。服务层与 CLI 复用同一 `run_pipeline` 内核：续跑语义遵循 §4.1.1；启动自检沿用 DR-M3-04 阶段集口径——环境缺失时任务进入 `failed` 并在 error 写明缺失项，不崩服务进程。

**REST API**（请求/响应均为 JSON；错误以 `{"detail": ...}` + 4xx/409 返回）：

| 方法 / 路径 | 语义 |
|---|---|
| `GET /` | 静态页（package data `web/static/index.html`，无构建，原生 fetch/EventSource） |
| `GET /api/jobs` | 任务列表（id/source/stage/progress/created_at/updated_at，创建时间倒序） |
| `POST /api/jobs` | body `{source, chunk_seconds?, overlap_seconds?, language?, hotwords?, summarize?}`；**source 仅接受 http/https URL**（Web 面 URL-only，本地文件请用 CLI `v2s run`；v1.12，DR-M4-05），空或非 URL → 400；成功 → 201 + 任务对象，任务入队（`queued`） |
| `GET /api/jobs/{id}` | 任务详情：job.json 全文 + 产物就绪标记（transcript/summary）；不存在 → 404 |
| `POST /api/jobs/{id}/resume` | 非终态 / `failed` → 重新入队（走 §4.1.1 续跑）；`done + params.summarize=true + summary.md 缺失/失效` → 重新入队**仅跑 summarize**（M2 补摘要路径，与 CLI `resume` 同语义；v1.12，DR-M4-03）；`done` 且产物齐全（或 `summarize=false`）→ 200 no-op；`queued` / 运行中 → 409 |
| `GET /api/jobs/{id}/events` | SSE 进度流（契约见下） |
| `GET /api/jobs/{id}/transcript` | `transcript.txt` 纯文本；未就绪 → 404 |
| `GET /api/jobs/{id}/summary` | `summary.md` 纯文本；未就绪 → 404 |

**`{id}` 路由校验（v1.12，DR-M4-06）**：所有 `/api/jobs/{id}/...` 路由先以正则 `^\d{8}-\d{6}-[a-z0-9]{4}$` 校验 id，不匹配 → 404（不暴露存在性差异）；解析任务目录时 `resolve()` 后必须位于 jobs 根内（双保险防路径穿越）。

**SSE 事件契约**：`GET /api/jobs/{id}/events`；连接即回放当前状态快照（`event: snapshot`），随后按事实推送 `event: stage | progress | done | failed`，`data` 为 JSON `{job_id, stage, progress, detail, error?}`。**快照/订阅竞态闭合（v1.12，DR-M4-04）**：在同一把 per-job 锁内「先注册订阅、再读取状态生成快照」——订阅之后发生的事件必达；允许「快照与紧随其后的同阶段事件重复」（客户端按内容幂等渲染），不允许丢失。**终态关闭（v1.12，DR-M4-02）**：任务到达终态后服务端发送 `done`/`failed` 并关闭流；**静态页必须在收到 `done`/`failed` 后调用 `eventSource.close()`**，阻断浏览器自动重连（否则形成「重连 → 回放 → 关闭」循环）。 **持久化对应物（v1.13）**：SSE 为实时推送，任务级持久时间线是 §4.1 的 `events.log`（pipeline 层写入，Web 任务自动具备，静态页不改）。

**JobRunner（单 Worker）**：进程内 FIFO 队列 + 单工作线程串行执行 `run_pipeline`（§4.1 已定：ASR 吃满 CPU，排队即可）；pipeline 的 `on_event` 钩子桥接为按 job_id 分发的 SSE 发布；异常 → `failed` + 可读 error。**重启恢复**：服务启动扫描 jobs 根，非终态任务标记 `failed`、error 为「服务重启中断，可 resume」（**不自动重跑**：长任务重跑须由用户显式触发，UI 提供重试 → `POST resume`）；`done` / `failed` 原样列出。

**注入缝（测试纪律延续，禁止 monkeypatch）**：`create_app(*, runner=None, jobs_root=None)`；`JobRunner(pipeline_fn=run_pipeline)` 可注入 fake；自动化测试经 ASGI 测试客户端进行，不监听真实端口。

**静态页**：任务列表 + 提交表单（URL + 摘要开关）+ 详情视图（阶段进度 + SSE 状态 + 逐字稿/摘要展示）；单文件无构建，随包安装。**XSS 防护（v1.12，DR-M4-07）**：逐字稿/摘要/标题等不可信文本一律用 `textContent` 写入（摘要不渲染为 HTML，`<pre>` 纯文本展示），源码不得用 `innerHTML` 拼接不可信内容；收到 `done`/`failed` 后调用 `eventSource.close()`（DR-M4-02）。

## 5. 项目结构

```text
videoSummary/
├── docs/
│   ├── DESIGN.md               # 本文档
│   └── review/                 # 评审区（流程 / 需求索引 / 报告 / 证据）
├── pyproject.toml
├── README.md
├── src/videosummary/
│   ├── cli.py                # typer 入口（run / resume / doctor / serve）
│   ├── pipeline.py           # 状态机编排 + 续跑起点检测 + 事件落盘（events.log，v1.13）
│   ├── models.py             # Segment / ChunkPlan / ChunkResult / JobStage
│   ├── config.py             # ~/.videosummary/config.toml + 环境变量
│   ├── deps.py               # ffmpeg/yt-dlp 定位（PATH + 缓存 bin）
│   ├── ingest/   base / ytdlp / local
│   ├── audio/    base / ffmpeg      # Audio Protocol + ffmpeg 实现
│   ├── segment/  base / fixed_overlap   # ★ 重叠分块（含 sidecar 校验）
│   ├── asr/      base / funasr_local    # ★ FunASR 后端
│   ├── summarize/ base / openai_compat  # ★ OpenAI 兼容摘要（M2；v1.13 调用级事件 + Retry-After）
│   ├── storage/  jobs               # job.json 状态机 + params 持久化
│   ├── web/      app / runner / static/index.html   # ★ FastAPI 应用 + JobRunner 单 Worker + 无构建静态页（M4，package data）
│   ├── prompts/  map.md.j2 / reduce.md.j2   # 摘要模板（package data，v1.8 随包安装）
│   └── transcript.py         # 逐字稿写出
└── tests/                    # 纯逻辑单测（不依赖 ffmpeg/模型）
                              # 注：仓库根 prompts/ 为开发期回退副本（v1.8 前遗留），
                              # 模板规范来源以包内 videosummary/prompts/ 为准（§4.3）
```

## 6. 里程碑

| 里程碑 | 内容 | 验证标准 |
|---|---|---|
| **M1 内核** | pipeline 五阶段内核（summarize 为跳过桩）+ 重叠分块 + FunASR + 断点续跑 | 见 M1 验收单（§6.1） |
| **M2 摘要** | OpenAI 兼容 summarizer + map-reduce + 模板 | 见 M2 验收单（§6.2） |
| **M3 CLI** | typer 命令完善 + 配置文件 + 环境自检自愈 | 见 M3 验收单（§6.3） |
| **M4 服务** | FastAPI + SSE + 无构建 Web 页 | 见 M4 验收单（§6.4） |
| **M5 可观测性** | 事件落盘 events.log + LLM 调用级事件 + 失败 run.json + 超时默认值/Retry-After | 见 M5 验收单（§6.5） |

### 6.1 M1 验收单

**A. 自动化验收（可复现，fixture + mock）**

- **输入**：合成音频 fixture——脚本用 ffmpeg 生成约 1205s 的 16kHz WAV（背景正弦音，在 595–607s 叠加标记音）；ASR 用 mock 后端（按块返回固定句段，含跨界句与无 `sentence_info` 回退用例）。
- **命令**：`python -m pytest -q -p no:cacheprovider`（含端到端用例：首跑 → 中断 → 续跑 → 参数变化重跑）。
- **期望**：合并结果在 600s 边界无缺口、无重复；续跑不重切有效块；`chunk_seconds` 变化触发全部重切；无 `sentence_info` 的块文本不丢失。
- **判定**：全部用例通过；证据（命令 + 输出）归档 `docs/review/records/evidence/`。

**B. 真实视频验收（人工验收单）**

- **输入**：人工在验收时指定一个 ≥10 分钟的 B 站视频 URL，记录 URL 与获取时间。
- **命令**：`v2s run <URL> -o ./out`；转写中途 `Ctrl+C` 后 `v2s resume ./out`。
- **期望**：任务最终 `done`；`transcript.txt` 在 590–610s 区间句子完整连续（无半句、无缺段）；续跑未重做已完成的下载/转写。
- **判定**：人工核对 `transcript.txt` 590–610s 片段；`job.json`/`run.json`/`transcript.{txt,json}` 归档 `docs/review/records/evidence/`。

### 6.2 M2 验收单（v1.3 重写）

**A. 自动化验收（可复现，mock LLM）**

- **输入**：
  - **M1 fixture**：合成 1205s 音频 + mock ASR 的 transcript（4 个短句，仅 1 片）——用于开关组合、未配置、单片续跑等不依赖片数的断言；
  - **M2 fixture（v1.5，DR-M2-07；v1.6 定案 DR-M2-11 选项③）**：由 mock ASR 在各块信任区内产生 120 句 × 约 110 字符 ≈ 12000+ 字符的长 transcript（**走完整 `run_pipeline`**，不新增预置 transcript 入口），按 3000 字符/片切出 **≥4 片**；Summarizer 用可控 mock/OpenAICompatSummarizer + 注入 chat_fn（可注入指定片抛异常、可记录在飞片数）——用于并发、partial 缓存、失效键等依赖多片的断言。
  - mock 一律经 `run_pipeline(..., summarizer=mock)` 注入（DR-M2-05，禁止 monkeypatch）。
- **命令**：`PYTHONPATH=src python -m unittest discover -s tests -p "test_summarize*.py" -v`。
- **期望**：
  1. 六段式：`summary.md` 六个二级标题齐全且顺序固定（概览/要点/脉络/细节/观点/行动），空段写“无”；
  2. 模板渲染：map 模板收到 `chunk_text`（片内每句带 `[HH:MM:SS]`）/`chunk_index`/`chunk_count`，reduce 模板收到 `title`/`partials`；
  3. 中断续跑（**M2 fixture**，DR-M2-12）：片 0 成功落盘后片 1 抛异常 → `stage=failed` → `resume` 后片 0 partial 复用（mtime 不变）、只补片 1 及之后、最终 `done`；
  4. 缓存失效（统一 `summary_key`，逐项断言，DR-M2-09）：
     - map 模板 / model / language / `max_tokens` 任一变化 → 相关 partial 全部重算（mtime 全变）且 `summary.md` 重算；
     - reduce 模板变化 → **仅** `summary.md` 重算，全部 partial 复用（mtime 不变）；
     - `base_url` 变化 → partial 与 `summary.md` 均复用（显式非失效键）；
  5. 并发（DR-M2-03/07，M2 fixture）：`map_workers=4` 下 mock 记录最大在飞片数 **≥2 且 ≤4**；`map_workers=1` 时最大在飞 =1；partials 按片序（index 升序）合并，与完成顺序无关；
  6. 原子性与完整性（DR-M2-04）：损坏/半写 partial 视为 miss 重算；缺标题的 `summary.md` 视为失效重算；最终 `summary.md` 由 `os.replace` 落盘（无半成品窗口）；
  7. 开关组合（DR-M2-01/10）：
     - 全新任务：已配置 LLM + `--no-summary` → 无 `summary.md`；
     - 已有摘要任务：`run` 同源重跑 + `--no-summary` → 旧 `summary.md`/`summary/` 保留且有明确提示；
     - `done + summarize=false` 的 `resume` 为 no-op；`done + summarize=true + 缺 summary.md` 的 `resume` 自动补摘要；
  8. 未配置 LLM：跳过摘要并提示、`stage=done`、无 `summary.md`；`resume` 补摘要提示未配置且不报错。
- **判定**：全部用例通过；证据（命令 + 输出）归档 `docs/review/records/evidence/m2/`。

**B. 真实 LLM 验收（人工验收单）**

- **输入**：M1 已验收真实视频任务目录（BV1cAyYzxEaT）+ 人工届时指定的 LLM 配置（base_url / api_key / model）。
- **命令**：`v2s resume <任务目录>`（补摘要）。
- **期望**：产出 `summary.md`，六段标题齐全；`run.json` 记录 model 且全文无 api_key 明文。
- **判定**：六段齐全且非空（空段写“无”）；人工抽查“脉络”一段时间段标注与 `transcript.json` 对应；真实调用记录（脱敏）归档 `docs/review/records/evidence/m2/`。

### 6.3 M3 验收单（v1.8 重写，v1.9/v1.10 修订）

**A. 自动化验收（可复现）**

- **输入**：临时构造的 PATH/bin 目录（模拟 ffmpeg 缺失/命中各检测位）；包内模板；fake downloader（注入，不做真实下载）。
- **命令**：`PYTHONPATH=src python -m unittest discover -s tests -p "test_doctor*.py" -v`（CLI smoke 经 typer `CliRunner`；`--fix` 流程注入 fake downloader，不依赖真实下载）。
- **期望**：
  1. 检测顺序：`locate_tool` 按 工具环境变量（`VIDEOSUMMARY_FFMPEG`/`VIDEOSUMMARY_FFPROBE`/`VIDEOSUMMARY_YTDLP`）→ PATH → `~/.cache/videosummary/bin` → 旧 skill 缓存 的顺序命中（§7.1）；环境变量空串视为未设置；
  2. `doctor` 输出逐项 OK/缺失与修复建议；全就绪退出码 `0`，有缺失退出码 `2`；输出不含 api_key；
  3. funasr 解释器口径：doctor 报告选定解释器；构造“当前解释器无 funasr、候选 venv 有”（及反向）两种场景，探测结果与报告一致（子进程探测可用 fake 解释器脚本模拟）；
  4. 包数据：安装态等价路径下 `importlib.resources` 可读 `map.md.j2` / `reduce.md.j2`，且与仓库根 `prompts/` 回退副本一致；
  5. 启动自检按阶段集：纯补摘要（transcript 有效）场景不查 funasr/ffmpeg 也能进入摘要；缺 ffmpeg 且需转写时 `run` fail fast、退出码 `2`、任务目录无产物；
  6. `--fix` 流程（fake downloader）：成功安装、sha256 不匹配清理且不覆盖已有工具、重复执行幂等；
  7. CLI smoke：`run --help` / `resume --help` / `doctor --help` 正常；
  8. LLM 非阻断（DR-M3-09）：模拟其余项全就绪 + LLM 未配置 → doctor 报告「未配置（可选）」、不计入缺失项，退出码 `0`。
- **判定**：全部用例通过；证据归档 `docs/review/records/evidence/m3/`。

**B. 人工验收单（干净环境，v1.9 拆两场景，v1.10 修订，落实 DR-M3-01/04/08/09/10）**

> 两场景的步骤均**逐条独立执行，不用 `&&` 串联**：doctor 的非零退出（funasr 或工具缺失时）属预期状态，不阻断后续步骤（DR-M3-10）。

- **场景①：干净 venv + 保留工具缓存**（不装 funasr）：
  - 命令：干净 venv 中 `pip install .` → `v2s doctor` → `v2s resume .acceptance/m1/bv1c-out`（M2 B 复跑，验证安装后 `v2s` 入口与包内模板；任务已完成，不触发 ASR）。
  - 期望：doctor 的 funasr 项按选定解释器口径报告——本机存在具备 funasr 的候选 venv 时该项 OK（报告选定解释器，并提示当前解释器缺 funasr 时 run 需用重启命令）；不存在时报告缺失并标注「仅转写需要」，此时 doctor exit 2 为**预期状态**（DR-M3-10）。resume 命中 `summary_key` 复用或摘要重建成功，exit 0；产物布局与源码运行一致。
- **场景②：清工具缓存 + 自愈 + `v2s run` 端到端**（Windows 真实下载）：
  - **解释器前提（v1.10，DR-M3-08，选项①）**：本场景全程在**选定解释器**（按 §7.1 解释器顺序解析所得、具备 funasr/torch 的解释器；本机验收用旧 skill venv `~/.cache/video-to-summary/venv`）下执行，doctor 与 run 同一解释器口径。该解释器需可导入本包（`pip install .` 或等效 `PYTHONPATH`）；命令一律经 `<选定解释器> -m videosummary.cli …`（或该 venv 安装后的 `v2s` 入口）发出。当前 shell 的默认 python 是否为选定解释器不影响本场景结论。
  - 命令：备份并清空 `~/.cache/videosummary/bin` → `v2s doctor`（报告 ffmpeg 等缺失，exit 2）→ `v2s doctor --fix`（真实下载 + sha256 校验 + 落盘）→ `v2s doctor`（exit 0）→ `v2s run <本地 fixture 或短视频 URL> -o <新目录>`。
  - 期望：`--fix` 后 doctor exit 0；`v2s run` 一条命令端到端 exit 0，`transcript.txt`/`summary.md`（已配置 LLM 时）齐全。当前解释器缺 funasr 导致的 fail fast + 重启命令路径不在本场景演示，由 §6.3A 第 3 条（fake 解释器正反向场景）覆盖。
- **判定**：两场景均达成期望；doctor/resume/run 输出与下载校验记录归档 `docs/review/records/evidence/m3/`。

### 6.4 M4 验收单（v1.11 重写）

**A. 自动化验收（可复现，注入 fake pipeline，不开真实端口）**

- **输入**：`create_app(runner=JobRunner(pipeline_fn=fake), jobs_root=临时目录)`；ASGI 测试客户端。
- **命令**：`PYTHONPATH=src python -m unittest discover -s tests -p "test_web*.py" -v`。
- **期望**：
  1. 创建任务：`POST /api/jobs` 合法 body → 201，`job_id` 符合 `<yyyymmdd-hhmmss>-<随机4位>`；`source` 空 → 400；`job_id` 冲突自动重试（注入碰撞序列）；**source 为非 http/https 字符串 → 400（DR-M4-05）**；
     - 安全边界：**非回环 `--host` 拒绝启动（DR-M4-01）；非法 id（含 `..`/路径分隔符/不符正则）一律 404 且不逃逸 jobs 根（DR-M4-06）**；
  2. 端到端（fake pipeline）：任务 `queued → … → done`；详情含产物就绪标记；`transcript`/`summary` 端点未就绪 404、就绪 200；
  3. SSE：连接即收 `snapshot` 回放；运行中收到 `stage` 序列与终态事件；终态后流关闭；**竞态用例（DR-M4-04）：可控 fake 在「注册订阅」与「生成快照」之间制造阶段变化，断言该事件不丢（允许与快照重复）**；
  4. 单 Worker 串行：并发提交 2 个任务 → 第 2 个保持 `queued`，第 1 个 `done` 后才启动；
  5. 重启恢复：预置非终态 job.json → 新应用实例扫描后标记 `failed`（error 含「服务重启中断」）；`POST resume` 重新入队并跑至 `done`；**`done + summarize=true + 缺 summary.md` → resume 入队后仅跑 summarize（DR-M4-03）**；`done` 产物齐全 resume → no-op；运行中任务 resume → 409；
  6. 失败路径：fake pipeline 抛错 → 任务 `failed` + 可读 error，SSE 收到 `failed`；
  7. 静态页：`GET /` 200；内容含 EventSource 使用、**收到终态后 `eventSource.close()`（DR-M4-02）**；源码断言**无 `innerHTML` 拼接不可信内容**（DR-M4-07）；
  8. 任何 API 响应不含 api_key。
- **判定**：全部用例通过；证据归档 `docs/review/records/evidence/m4/`。

**B. 人工验收单（真实环境）**

- **输入**：选定解释器环境（具备 funasr/torch，§7.1 口径）；已配置 LLM。
- **命令/步骤**：`v2s serve` → 浏览器打开 `http://127.0.0.1:8321` → 提交一个 B 站短视频 URL → 观察 SSE 进度推送 → 读取逐字稿与摘要。
- **期望**：仅回环监听（DR-M4-01，B 不验收远程访问）；三步操作无报错；进度事件与阶段一致；**任务终态后页面无持续重连/重复请求**（DR-M4-02）；逐字稿/摘要可读；任务目录布局与 CLI 产物一致（`<jobs根>/<job_id>/`）。
- **判定**：人工浏览器操作记录（截图/日志）归档 `docs/review/records/evidence/m4/`。

### 6.5 M5 验收单（v1.13 新增；v1.14 修订，DR-M5-01~07）

**A. 自动化验收（可复现，fake transport + 注入缝，走生产重试路径）**

- **输入**：M2 fixture（≥4 片 transcript）；`run_pipeline(..., summarizer=OpenAICompatSummarizer(..., transport=fake, sleep_fn=fake, event_hook=...), event_writer=...)` 注入，纪律同 §6.2A，禁止 monkeypatch。**至少一条用例走生产默认路径（DR-M5-08）**：不显式传 `summarizer`，经 `run_pipeline(..., llm_transport=fake, llm_sleep_fn=fake)` 驱动默认构造的 summarizer，断言 `events.log` 含 `event_type="llm"` 行。
- **命令**：`python -m pytest -q -p no:cacheprovider`（新增事件日志与重试事件用例）。
- **期望**：
  1. **events.log schema**：任务跑完后 `<任务目录>/events.log` 存在，逐行 JSON 可解析；每行必填 `v=1`/`ts`/`run_id`/`seq`/`event_type`/`stage`；同一执行内 `run_id` 一致；阶段事件序列与 `job.json` 状态迁移一致；每行含同一 `run_id` 内单调递增的 `seq`（DR-M5-09）；终态有对应行——**失败任务必须存在 `failed` 终态行**（DR-M5-10）；`resume` 后事件**追加**且带**新 run_id**（DR-M5-02）；
  2. **LLM 调用级事件（生产重试路径，DR-M5-01/03）**：fake transport 使某 map 片前 2 次返回 500、第 3 次 200 → events.log 含该片 `attempt` 1/2/3 各一条，`result` 依次为 `retry`/`retry`/`ok`，`elapsed_s` ≥ 0 且 `wait_s` 记录退避秒数；`kind="map"` 且 `slice_index` 正确；reduce 调用产生 `kind="reduce"`、`slice_index=null` 事件；全文无 api_key、无响应体；
  3. **429（DR-M5-05）**：fake transport 返回 `429 + Retry-After: 2` → 注入的 `sleep_fn` 记录实际等待 ≥ 2s；`Retry-After` 为 HTTP-date 形式同理；无该头或解析失败时按指数退避；
  4. **失败 run.json + 脱敏（DR-M5-04）**：fake transport 恒失败 → `run.json` 存在且 `status="failed"`、`failed_stage="summarizing"`、`error` 含「片 i/N」（reduce 失败时为「reduce 阶段」）；成功任务 `status="done"`；4xx 响应体含哨兵字符串 → `job.json`/`run.json`/`events.log` 全文无哨兵；
  5. **日志旁路（DR-M5-06/09）**：注入写失败的 `event_writer` 或抛异常的 `event_hook` → 主流程结果与产物不受影响；
  6. **崩溃半行容错（DR-M5-07）**：events.log 末尾构造不可解析半行 → 读取方跳过该行，此前事件仍可解析；
  7. **配置默认值**：无配置项时 `timeout_seconds == 120`。
- **判定**：全部用例通过；证据（命令 + 输出）归档 `docs/review/records/evidence/m5/`。

**B. 真实 LLM 验收（人工验收单）**

- **输入**：M2 B 已验收任务目录（或任一 done 且摘要可失效重建的任务）+ 真实 LLM 配置。
- **命令/步骤**：① 正常 `v2s resume`（补摘要）→ 核对 `events.log` 的 LLM 事件（含 `kind=map/reduce`）时间线与 `summary/part_*.json` mtime 一致；② 临时把 `timeout_seconds` 设为 `1` 制造必现超时 → 观察每片/reduce 重试事件逐条落盘、最终 `error` 含失败定位（「片 i/N」或「reduce 阶段」）、`run.json` 为 `status="failed"`；③ 恢复配置后 `resume`，仅补失败片至 `done`。
- **期望**：三次执行的 `events.log` 连续累积、**可由 `run_id` 区分三次执行边界**；全过程无需人工反推即可回答「哪次执行、卡在哪片/reduce、重试几次、每次多久」。
- **判定**：人工核对记录（events.log 摘录 + 命令）归档 `docs/review/records/evidence/m5/`。

## 7. 风险

1. **依赖体积**：torch+funasr 约 2GB，不走 pip 硬依赖。M3 环境契约（v1.1，DR-07）：
   - **检测顺序**：工具环境变量（`VIDEOSUMMARY_FFMPEG` / `VIDEOSUMMARY_FFPROBE` / `VIDEOSUMMARY_YTDLP`，空串视为未设置，v1.9 定名 DR-M3-05）→ PATH → `~/.cache/videosummary/bin` → `~/.cache/video-to-summary/bin`（旧 skill 缓存，兼容复用）。
   - **Python 解释器**：`VIDEOSUMMARY_PYTHON` → `~/.cache/videosummary/venv` → `~/.cache/video-to-summary/venv`（MVP 复用）→ 当前解释器。
   - **自愈动作**：缺 ffmpeg/yt-dlp → 下载到 `~/.cache/videosummary/bin`；缺 funasr → 引导创建 venv 并安装。
   - **失败提示**：列出缺失项 + 一键修复命令；不自愈失败时明确退出码与说明。
   - **目录关系**：配置与任务数据在 `~/.videosummary/`（config.toml、jobs/）；缓存与便携工具在 `~/.cache/videosummary/`。
2. **长文摘要**：1 小时视频约 1 万字可直进上下文；更长走 map-reduce。
3. **双平台**：ffmpeg/yt-dlp 下载逻辑已在 Windows 验证，macOS 路径待重测。
