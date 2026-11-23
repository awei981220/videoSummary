# M3-R1 Gate D 响应（被评审方提交）

> 提交方：设计方
> 对应评审报告：`M3-R1-design-review.md`（M3-R1，结论：不通过，4 Major + 3 Minor）
> 基线：v1.8 `sha256:46d0a008ab5ee14b81a8ee12aaccb93ce8a79984b12c201e75e34ab9daf23292` → 本轮修订为 v1.9

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置 | 验证 |
|---|---|---|---|---|
| DR-M3-01 | 接受并修改 | `REQUIREMENTS.md:159`“`v2s run` 一条命令端到端”；v1.8 §6.3B 只有 doctor + resume | v1.9 §6.3B 场景② 末尾补 `v2s run <本地 fixture 或短视频 URL> -o <新目录>`，期望 exit 0 且 transcript/summary 齐全 | 见 §3 摘要 1 |
| DR-M3-02 | 接受并修改 | v1.8 §4.5“下载便携版”无 URL/版本/sha256/回滚 | v1.9 §4.5 新增“--fix 下载契约”：`tools_manifest.toml`（随包 package data，按平台给 url/version/sha256/size/归档内路径）、临时文件 + sha256/size 校验 + `os.replace`、失败清理不覆盖已有工具、幂等、离线/校验失败 exit 2；制品源定名（yt-dlp GitHub release、ffmpeg Windows gyan.dev / macOS evermeet.cx）；sha256 实际值在 M3 编码时按真实制品填写并交 Gate C 复核 | 见 §3 摘要 2 |
| DR-M3-03 | 接受并修改 | v1.8 §4.5“funasr/torch（按 §7.1 检测顺序定位）”未定义用哪个解释器检查 | v1.9 §4.5“funasr/torch 的解释器口径”：doctor 解析并报告选定解释器、子进程 `python -c "import funasr, torch"` 探测；run/resume 同一选择；当前解释器缺而选定解释器有时给出可执行重启命令；M3 不做跨解释器转发 | 见 §3 摘要 3；验收 A 第 3 条覆盖正反向场景 |
| DR-M3-04 | 接受并修改 | v1.8 §6.3B“清缓存 + resume 期望 exit 0”与 §4.5“缺 ffmpeg fail fast exit 2”矛盾；干净 venv 无 funasr 同样冲突 | v1.9 §4.5 启动自检改为“按本次实际执行的阶段集判定所需工具”，纯补摘要/全缓存复用不查 ffmpeg/funasr；§6.3B 拆场景①（干净 venv 保留工具缓存 → resume 已完成任务）与场景②（清缓存 → doctor exit 2 → --fix → v2s run） | 见 §3 摘要 4 |
| DR-M3-05 | 接受并修改 | v1.8 §6.3A 要测“环境变量/配置”优先级却无键名 | v1.9 §7.1 定名 `VIDEOSUMMARY_FFMPEG`/`VIDEOSUMMARY_FFPROBE`/`VIDEOSUMMARY_YTDLP`，空串视为未设置；§6.3A 第 1 条同步 | 见 §3 摘要 5 |
| DR-M3-06 | 接受并修改 | v1.8 验收不含 `--fix` 任何证据 | v1.9 §4.5 下载契约 + §6.3A 第 6 条（fake downloader 三用例：成功/校验失败清理/幂等）+ §6.3B 场景②（Windows 真实下载） | 见 §3 摘要 6 |
| DR-M3-07 | 接受并修改 | v1.8 §5 结构树 `cli.py # typer 入口（run / resume / serve）` 与 §4.5 命令清单不一致 | v1.9 §5 改为 `run / resume / doctor`（serve 标注 M4） | 目检 |

## 2. 不接受项的理由

无。七条 Finding 全部接受。

## 3. 修改摘要（本轮，DESIGN.md v1.8 → v1.9）

1. **`v2s run` 端到端**：§6.3B 场景② 收尾命令为 `v2s run` 全新任务（本地 fixture 或短视频 URL），期望 exit 0 与产物齐全。
2. **`--fix` 下载契约**：制品清单 `tools_manifest.toml` 随包（URL/版本/sha256/size/归档内路径，按平台）；下载→临时文件→校验→`os.replace`；失败清理、不覆盖可用工具、幂等；离线/校验失败 exit 2 + 手动指引；真实下载验收限 Windows（本机平台），macOS 等其余平台 fake downloader。
3. **解释器口径**：doctor 报告选定解释器（§7.1 顺序）并子进程探测 funasr/torch；run/resume 同一选择；不一致时给“用选定解释器重启”命令；明确 M3 不做跨解释器转发。
4. **按阶段集自检**：启动自检所需工具由“本次实际执行的阶段集”决定；纯补摘要不查 ffmpeg/funasr；§6.3B 拆两个自洽场景（① 干净 venv 保留工具；② 清缓存 + --fix + run）。
5. **工具环境变量定名**：`VIDEOSUMMARY_FFMPEG`/`VIDEOSUMMARY_FFPROBE`/`VIDEOSUMMARY_YTDLP`（空串=未设置）。
6. **`--fix` 验收**：A 第 6 条 fake downloader 三用例；B 场景② 真实下载。
7. **结构树**：`cli.py` 注释改 `run / resume / doctor`（serve 标注 M4）。
8. **变更说明**：§0 新增 0.1（v1.8→v1.9），历史小节顺移为 0.2–0.10；文头留档 v1.8 基线哈希。

- 设计文档：v1.8 → v1.9，变更章节 §0/§4.5/§5/§6.3/§7.1。
- 代码/测试：无改动（纯设计修订）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（7 条全部接受并修改）
- [x] 修改后可核对：v1.9 改动点章节锚点见上表；评审方可 diff v1.8 基线 `46d0a0…` 复核
- [x] 单元测试通过：本轮无代码改动，`PYTHONPATH=src python -m unittest discover -s tests` 维持 48 用例 OK
- [x] 编译/静态检查：不适用（纯文档）
- [x] §6.3B 两场景与 §4.5 启动自检已消除逻辑矛盾（场景① 不触发 ASR 故不需 funasr；场景② 先 --fix 再 run）
- [x] 非目标未被引入；M1/M2 已验收行为不变
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
