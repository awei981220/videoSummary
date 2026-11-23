# M3 R2 设计/需求评审报告（Gate D）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.9 的 M3 增量（DR-M3-01~07 修订） |
| 基线 | `sha256:4f298ed93c08ea467450e72758d55c72e9128b553f9255acace5cc356c311d0d` |
| 轮次 | **M3-R2 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：R1 的 4 Major/3 Minor 已闭合；但 B 场景②“干净环境 `v2s run`”与 funasr/解释器契约矛盾（1 Major），另有 2 个 Minor |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（v1.9） | 说明 |
|---|---|---|---|
| DR-M3-01 `v2s run` 端到端 | `CLOSED` | `docs/DESIGN.md:418-420` | 场景② 新增 `v2s run <本地 fixture 或短视频 URL>`，期望 exit 0 + transcript/summary 齐全。 |
| DR-M3-02 `--fix` 下载来源/校验 | `CLOSED` | `:299-306`、`:431-437` | `tools_manifest.toml`（平台/url/version/sha256/size/归档路径）、临时文件+校验+`os.replace`、失败清理/不覆盖、幂等、离线/校验失败 exit 2；Windows 真实下载，其余 fake。 |
| DR-M3-03 funasr 解释器 | `CLOSED` | `:297`、`:406` | 报告选定解释器；子进程 `python -c "import funasr, torch"`；run/resume 同选择；缺时给重启命令；不做跨解释器转发。 |
| DR-M3-04 清缓存 vs resume | `CLOSED` | `:307`、`:415-420` | 启动自检按实际阶段集；纯补摘要不查 ffmpeg/funasr；B 拆两场景。但场景②由此产生新问题（DR-M3-08）。 |
| DR-M3-05 工具环境变量 | `CLOSED` | `:406`、`:431` | `VIDEOSUMMARY_FFMPEG/FFPROBE/YTDLP`，空串视为未设置。 |
| DR-M3-06 `--fix` 验收 | `CLOSED` | `:403`、`:418-420` | A 第 6 条 fake downloader 三用例；B 场景② Windows 真实下载。 |
| DR-M3-07 结构树 | `CLOSED` | `:319` | `cli.py` 改为 `run / resume / doctor`，serve 标 M4。 |

## 2. 新发现

### DR-M3-08 [Major] B 场景② 的 `v2s run` 在干净 venv 中缺少 funasr，且 M3 不转发解释器，验收无法同时满足

- **依据**：
  - `docs/DESIGN.md:297` 原句“`run`/`resume` 使用同一选择逻辑：当前解释器缺 funasr 而选定解释器具备时，**fail fast 并给出可执行的重启命令**……**M3 不实现跨解释器子进程转发**”；
  - `docs/DESIGN.md:299-306` `--fix` 只下载 ffmpeg/yt-dlp，缺 funasr 仍是“打印 venv 引导命令（不自动安装）”；
  - `docs/DESIGN.md:413-420` B 标题“干净环境”，场景① 明确干净 venv 不装 funasr；场景② 在 `doctor --fix` 后直接 `v2s run`，期望 `doctor exit 0` 且 `v2s run exit 0`。
- **观察**：场景②若沿用干净 venv，`--fix` 不会安装 funasr；`v2s run` 需要 transcribing，必然进入 funasr 检查。存在两种互斥结果：
  1. doctor 按当前干净 venv 检查 → funasr 缺失，`doctor` exit 2，达不到“`--fix` 后 doctor exit 0”；
  2. doctor 按选定旧 venv 检查 → doctor 可 exit 0，但当前 `v2s run` 所在解释器仍缺 funasr；M3 不转发，只能 fail fast 提示重启，达不到“`v2s run` exit 0”。
  
  场景②没有写出“用选定解释器重启/执行 `v2s run`”的命令，也没有在干净 venv 安装 funasr（2GB）的步骤。
- **影响**：M3 B 场景②（唯一 `v2s run` 端到端验收）无法按文档执行；M3 的核心验收路径被卡住。
- **请求动作**：明确场景②的运行解释器并三选一：① 用选定解释器执行 `<venv>/python -m videosummary.cli run …`；② 在干净 venv 安装 funasr/torch（并写入命令）；③ M3 实现跨解释器转发（与当前“不转发”相反，需改契约）。同时让 `doctor` 与 `v2s run` 使用同一解释器口径，期望 exit 0 才自洽。
- **状态**：`OPEN`

### DR-M3-09 [Minor] `doctor` 对“LLM 未配置”是否计入缺失/exit 2 未定义

- **依据**：`docs/DESIGN.md:296` 原句 doctor 检测“LLM 配置（仅报告已配置/未配置与 model 名）”；`:298` 原句“有缺失项 `2`”；`:420` 场景② 期望“`--fix` 后 doctor exit 0”。
- **观察**：LLM 是可选的（M1/M2 未配置时跳过摘要），但 doctor 的“缺失项”是否包含 LLM 未配置没有写。若包含，干净环境未配置 LLM 时 `doctor` 永远 exit 2，场景②的 exit 0 不成立；若不包含，需明确标注为“可选/非阻断”。
- **影响**：M3 B 场景②的 doctor 退出码不确定；用户也可能误以为必须配置 LLM 才能通过 doctor。
- **请求动作**：明确 LLM 未配置为“可选/非阻断”，或规定场景②必须预置 LLM 配置并写清；补 A 用例。
- **状态**：`OPEN`（Minor）

### DR-M3-10 [Minor] 场景① `doctor` 因 funasr 缺失 exit 2，与后续 resume 的命令链未说明

- **依据**：`docs/DESIGN.md:415-417` 场景① 原句“`v2s doctor` → `v2s resume ...`”；`:417` 期望“doctor 报告 funasr 缺失……resume exit 0”；`:298` “有缺失项 exit 2”。
- **观察**：场景① 的 `doctor` 按设计会因 funasr 缺失 exit 2；若验收者用 `&&` 串联，resume 不会执行。设计没有说明“doctor 非零后仍继续”，也没有把 doctor 的 exit 2 视为场景①的预期状态。
- **影响**：场景① 操作者可能误判失败；验收步骤不可机械复现。
- **请求动作**：写明场景① 的 `doctor` 期望 exit 2（funasr 仅转写需要）并独立执行下一步；或提供一个不把 funasr 计为缺失的 `doctor --summary-only` 视图（不新增需求，仅澄清）。
- **状态**：`OPEN`（Minor）

## 3. 过程备注（Advisory，不阻断）

- `M3-R1-design-response.md:35` 写“代码/测试：无改动（纯设计修订）”，但仓库在其后含 `b9a210c test(m2): 修复 test_template_rendering 并发顺序竞争`，改动了 `tests/test_summarize.py`。该改动是 M2 测试稳定性修复，不影响 M3 设计判断；但响应范围描述与仓库事实不一致，建议后续响应注明“另有 M2 测试修复”或拆开提交，避免基线混淆。

## 4. 通过项

- `--fix` 的制品清单、版式（url/version/sha256/size/路径）、临时文件+校验+`os.replace`、失败清理、幂等、离线/校验失败 exit 2，已形成可实施契约。
- funasr/torch 的选定解释器、子进程探测、报告与重启命令，方向正确，解决了“doctor 当前解释器误报”。
- 启动自检按阶段集、纯补摘要不查 ffmpeg/funasr，解决了 R1 的核心矛盾；B 拆场景①/② 的结构正确。
- 工具环境变量、结构树、fake/真实 `--fix` 验收均已补齐。
- 非目标未被引入。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 1（DR-M3-08），Minor 2（DR-M3-09/10）。
- 结论：**M3-R2 不通过**。设计方需修订 v1.10，重点把场景②的 `v2s run` 解释器/ funasr 路径写死，并澄清 doctor 的 LLM/退出码语义。
- 下一动作：
  1. 设计方提交 `M3-R2-design-response.md`；
  2. 修订 v1.10；
  3. 冻结基线，进入 **M3-R3**（最后一轮）。
- 若 M3-R3 仍不通过：按 R-06/R-07 输出《分歧摘要》，不自动进入第 4 轮。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M3-R1 | 2026-11-23 | v1.8 `46d0a0…` | 不通过 | 4 | 修订 v1.9 |
| M3-R2 | 2026-11-23 | v1.9 `4f298e…` | 不通过 | 1（DR-M3-08） | 修订 v1.10，进入 M3-R3 |
