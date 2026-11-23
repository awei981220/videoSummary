# M3 R1 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.8 的 M3 增量（§2、§4.3、§4.5、§5、§6.3、§7.1） |
| 基线 | `sha256:46d0a008ab5ee14b81a8ee12aaccb93ce8a79984b12c201e75e34ab9daf23292` |
| 轮次 | **M3-R1 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：4 个 Major、3 个 Minor |

## 1. 逐条判定

| 条目 | 结论 | 依据 | 说明 |
|---|---|---|---|
| D-15 CLI 完整 + `v2s run` 端到端 | **部分** | `docs/review/REQUIREMENTS.md:159`、`:161`；`docs/DESIGN.md:393` | `run`/`resume`/`doctor` 已列，但 M3 验收只跑 `resume`，没有 `v2s run` 端到端（DR-M3-01）。 |
| D-15 环境自检/自愈 | **部分** | `docs/DESIGN.md:280-286` | 检测项/退出码/启动自检清楚；`--fix` 下载来源与校验缺失（DR-M3-02），funasr 检测解释器未定义（DR-M3-03）。 |
| D-15 配置文件 | 部分 | `docs/DESIGN.md:282` | doctor 报告 LLM 配置；配置文件解析失败、工具环境变量名未定义（DR-M3-05）。 |
| D-12 结构 | 部分 | `docs/DESIGN.md:299-315` | 包内 `prompts/` 已入树；`cli.py` 注释仍写 `run/resume/serve`（DR-M3-07）。 |
| D-17 双平台 | 部分 | `docs/DESIGN.md:413` | 明确 macOS 待重测；`--fix` 下载未给 macOS 制品/校验（并入 DR-M3-02）。 |
| M3 验收可复现 | **不符合** | `docs/DESIGN.md:392-395` | 清缓存场景与 `resume` fail-fast 冲突（DR-M3-04）。 |
| §3 非目标 | 符合 | `docs/DESIGN.md:132-134` | 未引入 M4 serve/Web 等。 |

## 2. 发现

### DR-M3-01 [Major] M3 验收没有执行 `v2s run` 端到端

- **依据**：`docs/review/REQUIREMENTS.md:159` 原句“**`v2s run` 一条命令端到端**”；`:161`“`v2s run` 一条命令跑通”；`docs/DESIGN.md:393` M3 B 命令只有 `pip install .` → `v2s doctor` → `v2s resume`；`:387` A 只有 `run --help`。
- **观察**：M3 验收 A 是 doctor/CLI help，B 是 resume 补摘要；`v2s run` 的真实端到端（新任务从 ingest 到 transcript/summary）没有被任何 M3 验收命令执行。
- **影响**：M3 可以在 `run` 主路径未验证的情况下通过；D-15 的“一条命令端到端”没有被证明。
- **请求动作**：在 B 增加 `v2s run <本地 fixture/URL> -o <新目录>`，期望 exit 0、`transcript.txt`/`summary.md` 齐全；或在 A 增加 `run` 的集成/烟测。不能只用 `resume` 代替。
- **状态**：`OPEN`

### DR-M3-02 [Major] `doctor --fix` 自动下载 ffmpeg/yt-dlp 没有来源、版本、校验与失败回滚

- **依据**：`docs/DESIGN.md:283` 原句“缺 ffmpeg/yt-dlp → **下载便携版**到 `~/.cache/videosummary/bin`”；`:409` 同义；全文未给出下载 URL、版本、平台选择、sha256、签名、临时目录、失败回滚。
- **观察**：这是 M3 自愈的核心路径，但设计只写“下载”。不同平台（Windows/macOS）制品、版本固定、完整性校验、下载中断/半写、回滚、离线失败、代理/证书均未定义；自动从网络取可执行文件存在供应链风险。
- **影响**：`--fix` 不可复现、不可审计；失败可能留下半写工具或覆盖可用版本；macOS 无法按当前契约实施。
- **请求动作**：给出每平台制品清单（URL/版本/sha256）、下载到临时文件、校验后 `os.replace`、失败清理/回滚、离线/HTTP 错误提示与退出码；`--fix` 幂等；至少一个平台做真实下载验收，其余平台注入 fake downloader 验证流程。
- **状态**：`OPEN`

### DR-M3-03 [Major] `doctor` 检测 funasr/torch 的“解释器”未定义，可能报告错误状态

- **依据**：`docs/DESIGN.md:282` 原句“funasr/torch（**按 §7.1 检测顺序定位**）”；`:408` 解释器顺序为 `VIDEOSUMMARY_PYTHON` → `~/.cache/videosummary/venv` → 旧 venv → 当前解释器；现有 `src/videosummary/deps.py:19-29` 只定位外部工具，不检查 Python 包。
- **观察**：`doctor` 进程本身运行在某个解释器里；若 funasr/torch 在 `VIDEOSUMMARY_PYTHON` 指向的 venv，而 doctor 直接 `import funasr`，会误报缺失；反之当前解释器有、pipeline 实际用另一个 venv，会误报 OK。设计没有定义“用哪个解释器检查”和“run 用哪个解释器”如何一致。
- **影响**：doctor 的 OK/缺失不可信；用户按错误提示修复；`run`/`resume` 仍可能因解释器不一致失败。
- **请求动作**：明确 selected interpreter 的解析结果写入报告；用该解释器子进程执行 `python -c "import funasr, torch"`（或等价探测）；`run`/`resume` 使用同一选择；补“当前解释器有、目标 venv 无”和反向用例。
- **状态**：`OPEN`

### DR-M3-04 [Major] §6.3B“清缓存 + resume”与启动 fail-fast 自相矛盾

- **依据**：`docs/DESIGN.md:392` 原句“**干净 venv（或清缓存目录 `~/.cache/videosummary`）** + M2 已验收任务目录”；`:393` 命令最后是 `v2s resume .acceptance/m1/bv1c-out`；`:394` 期望“exit 0 且产物齐全”；但 `:286` 规定缺 ffmpeg/ffprobe 时 `run`/`resume` **fail fast、退出码 2、不写任何任务产物**。
- **观察**：清空 `~/.cache/videosummary` 会移除便携 ffmpeg/ffprobe；`v2s resume` 启动自检必然失败（exit 2），与期望 exit 0 冲突。命令序列中也没有 `v2s doctor --fix` 或安装工具步骤。另一个独立冲突是：干净 venv 只 `pip install .`，不含 funasr/torch；而 M2 已完成任务已有 transcript/summary，resume 本不需要 ASR，但 `:286` 的启动自检若一律检查 funasr，仍会 fail-fast exit 2，同样与 B 的 exit 0 冲突。
- **影响**：M3 B 验收按文档无法通过；实现者只能自行猜测场景；也无法判断“resume 已完成任务”是否需要重装 2GB FunASR。
- **请求动作**：拆成两个场景：① 干净 venv（保留工具缓存、不装 funasr）→ doctor → resume 已完成 M2 任务；设计必须明确 startup preflight 按“本次实际要执行的阶段”检查（已完成任务不因缺 funasr 被拦）；② 清缓存 → doctor（报告缺失/exit 2）→ `doctor --fix`（或预置工具）→ resume/run。写清每步命令、期望退出码与产物，并补 `v2s run` 场景。
- **状态**：`OPEN`

### DR-M3-05 [Minor] 外部工具的环境变量/配置键名未定义

- **依据**：`docs/DESIGN.md:383` 原句“`locate_tool` 按 **环境变量/配置** → PATH → … 的顺序命中”；`:407` 同义；但未给出变量名/配置表键名；现有 `deps.py:19-29` 只查 PATH 和两个缓存目录。
- **观察**：验收 A 第 1 条要测“环境变量/配置”优先级，却没有可写的键名，测试无法确定。
- **影响**：检测顺序不可验证，用户无法显式覆盖工具路径。
- **请求动作**：定义如 `VIDEOSUMMARY_FFMPEG`/`VIDEOSUMMARY_FFPROBE`/`VIDEOSUMMARY_YTDLP`，或 `[tools]` 配置键；写优先级与空值语义，补测试。
- **状态**：`OPEN`（Minor）

### DR-M3-06 [Minor] `doctor --fix` 没有自动化或人工验收

- **依据**：`docs/DESIGN.md:381` 原句“CLI smoke 经 typer `CliRunner`，**不依赖真实下载**”；`:392-394` B 只跑 `doctor`/`resume`，没有 `doctor --fix`。
- **观察**：M3 的核心自愈动作没有任何验收证据；`--fix` 可能完全不可用而 M3 仍通过。
- **影响**：自愈能力未被证明；与 DR-M3-02 叠加。
- **请求动作**：至少增加注入 fake downloader 的 `--fix` 流程测试（成功/失败/幂等），并选一个平台做真实下载验收；证据归档 `evidence/m3/`。
- **状态**：`OPEN`（Minor）

### DR-M3-07 [Minor] §5 结构树的 `cli.py` 注释仍写 `run / resume / serve`

- **依据**：`docs/DESIGN.md:300` 原句“`cli.py # typer 入口（run / resume / serve）`”；`:278` 命令清单已改为 `run` / `resume` / `doctor`，`serve` 属 M4。
- **观察**：结构树与 §4.5 命令清单不一致；`doctor` 没出现在入口注释里。
- **影响**：实现者按结构树会漏掉 doctor；文档自洽性下降。
- **请求动作**：改为 `run / resume / doctor`，`serve` 标注 M4。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- `doctor` 的检测项、OK/缺失报告、退出码 0/2、不打印 api_key、不做 LLM 连通性调用，方向正确。
- `run`/`resume` 启动自检 fail-fast、退出码 2、不写任务产物，契约清晰（实现需在 `output.mkdir`/`Job.create` 前执行）。
- 模板解析顺序（env → package data → 仓库根回退）与 `prompts/` 入包结构，正确落实 AR-M2-01/CR-M2-01。
- §6.3A 的检测顺序、包数据、缺 ffmpeg fail-fast、CLI help 等自动化项可执行。
- 非目标未被 M3 增量引入。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 4（DR-M3-01/02/03/04），Minor 3（DR-M3-05/06/07）。
- 结论：**M3-R1 不通过**。设计方需在 R2 前逐条响应并修订 `docs/DESIGN.md` v1.9。
- 下一动作：
  1. 设计方提交 `M3-R1-design-response.md`；
  2. v1.9 闭合：验收加入 `v2s run`、`--fix` 制品/校验/回滚、funasr 解释器、清缓存场景拆分、工具键名与结构树；
  3. 冻结 M3-R2 基线。
- 若 M3-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不自动进入第 4 轮。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M3-R1 | 2026-11-23 | v1.8 `46d0a0…` | 不通过 | 4 | 修订 v1.9，进入 M3-R2 |
