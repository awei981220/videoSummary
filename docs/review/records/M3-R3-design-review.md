# M3 R3 设计/需求评审报告（Gate D · 终评）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `docs/DESIGN.md` v1.10 的 M3 增量（DR-M3-08/09/10 修订） |
| 基线 | `sha256:b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95` |
| 轮次 | **M3-R3 / 3** |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED` |
| 结论 | **通过**：R2 的 1 Major/2 Minor 全部闭合；M3 设计定稿，进入 Gate C |

## 1. R2 发现复核

| Finding | 状态 | 复核依据（v1.10） | 说明 |
|---|---|---|---|
| DR-M3-08 场景②解释器/funasr | `CLOSED` | `docs/DESIGN.md:433-436`、`:309` | 场景②全程在选定解释器（具备 funasr）下执行，命令经 `<选定解释器> -m videosummary.cli …` 或该 venv 的 `v2s`；doctor 与 run 同一口径；`doctor --fix` 仍只装 ffmpeg/yt-dlp，但 run 不再依赖当前干净 venv 的 funasr。 |
| DR-M3-09 LLM 可选/退出码 | `CLOSED` | `:308`、`:423` | LLM 未配置不计入缺失项、不影响退出码；A 第 8 条覆盖“其余就绪 + LLM 未配置 → exit 0”。 |
| DR-M3-10 场景①命令链 | `CLOSED` | `:428`、`:432` | 两场景步骤逐条独立执行、不用 `&&`；doctor 非零（funasr/工具缺失）属预期状态；场景①的 funasr 项按选定解释器口径条件化。 |

## 2. 新发现

无阻断项。按“收敛”原则，本轮不再引入 R1/R2 未提出的新问题。

**Advisory（不阻断）**：`tools_manifest.toml` 的真实 `sha256`/`size` 需在 M3 编码时按实际制品填写，并由 Gate C 的真实下载/校验证据核对；设计契约（字段、流程、失败语义）已足够，不在设计门重复要求。

## 3. 通过项

- `--fix` 下载契约完整：平台清单、URL/version/sha256/size/归档路径、临时文件 + 校验 + `os.replace`、失败清理、不覆盖可用工具、幂等、离线/校验失败 exit 2。
- funasr/torch 选定解释器 + 子进程探测 + 报告 + 重启命令，与“不跨解释器转发”一致；场景②已明确使用选定解释器。
- 启动自检按实际阶段集；纯补摘要/全缓存复用不查 ffmpeg/funasr；缺工具 fail fast、exit 2、不写任务产物。
- M3 B 两场景自洽：① 干净 venv + 保留工具 + 纯 resume；② 清工具缓存 + `--fix` + 选定解释器 `v2s run` 端到端。
- 工具环境变量、LLM 可选、doctor 退出码、结构树、`--fix` fake/真实验收均已闭合。
- 非目标未变；M1/M2 已验收行为不变。

## 4. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 0；Advisory 1（manifest 实际值留 Gate C）。
- 结论：**M3-R3 通过**，M3 设计定稿为 v1.10；不输出分歧摘要。
- 下一动作：进入 **M3 Gate C 编码/代码评审**；Gate C 必须核对：
  1. `tools_manifest.toml` 实际 sha256/size 与真实下载；
  2. 场景②选定解释器执行 `v2s run` 的安装/入口路径；
  3. `--fix` fake 三用例与 Windows 真实下载；
  4. 阶段集自检不写任务产物、纯补摘要不查 funasr/ffmpeg；
  5. M2 48 用例回归。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M3-R1 | 2026-11-23 | v1.8 `46d0a0…` | 不通过 | 4 | 修订 v1.9 |
| M3-R2 | 2026-11-23 | v1.9 `4f298e…` | 不通过 | 1 | 修订 v1.10 |
| M3-R3 | 2026-11-23 | v1.10 `b0b1aa…` | **通过** | 0 | M3 Gate C |
