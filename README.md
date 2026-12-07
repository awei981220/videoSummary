# videoSummary

把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 六段式结构化摘要**。

- **转写全程本地运行**：FunASR SenseVoiceSmall（CPU 可用），音视频不出本机
- **摘要可选**：走任意 OpenAI 兼容 LLM API（Kimi/MiniMax/DeepSeek…），不配置则只产逐字稿
- **断点续跑**：任务状态与各级缓存落盘，中断后 `resume` 从断点继续，不重复已完成的下载/转写/摘要
- **双入口**：CLI（`v2s run`）+ 本地 Web 服务（`v2s serve`，浏览器提交任务、SSE 实时进度、在线读结果）

当前版本 **v0.1**（M1–M4 全部里程碑验收通过）。设计与验收记录见 [docs/DESIGN.md](docs/DESIGN.md) 与 [docs/review/](docs/review/)。

## 快速开始

环境要求：Python ≥ 3.10（推荐 3.13）；Windows/macOS/Linux。

```bash
# 1. 创建虚拟环境并安装（含 funasr/torch，约 2GB）
python -m venv ~/.cache/video-to-summary/venv
~/.cache/video-to-summary/venv/Scripts/python -m pip install -e .   # Windows
# ~/.cache/video-to-summary/venv/bin/python -m pip install -e .     # macOS/Linux
~/.cache/video-to-summary/venv/Scripts/python -m pip install funasr torch

# 2. 环境自检（缺 ffmpeg/yt-dlp 等工具时按提示加 --fix 自动下载）
v2s doctor
v2s doctor --fix

# 3. 启动 Web 服务 → 浏览器打开 http://127.0.0.1:8321
v2s serve
```

**Windows PowerShell 完整流程**（`pip install -e .` 之后 `v2s` 入口落在 venv 的 `Scripts\` 下，任意目录直达，无需 `PYTHONPATH`）：

```powershell
# 只需一次：安装本项目到 venv
& "$HOME\.cache\video-to-summary\venv\Scripts\python.exe" -m pip install -e D:\kimi\Workspaces\videoSummary

# 之后每次使用，两种方式任选其一：

# 方式 A：不激活 venv，直接调入口（推荐，任意目录可用）
& "$HOME\.cache\video-to-summary\venv\Scripts\v2s.exe" doctor
& "$HOME\.cache\video-to-summary\venv\Scripts\v2s.exe" serve

# 方式 B：先激活 venv 再敲 v2s（每个新窗口激活一次）
& "$HOME\.cache\video-to-summary\venv\Scripts\Activate.ps1"
v2s doctor
v2s serve
# 若激活脚本被策略拦截：Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

在网页里粘贴一个视频 URL（如 `https://www.bilibili.com/video/BV…`）→ 提交任务 → 实时看阶段进度 → 完成后点「查看逐字稿」「查看摘要」。

> 不安装也能跑：仓库根目录下用 `PYTHONPATH=src python -m videosummary.cli …` 替代 `v2s …`
>（PowerShell 先 `$env:PYTHONPATH='src'`；Git Bash 直接前缀 `PYTHONPATH=src`）。

## 命令参考

```bash
v2s run "https://www.bilibili.com/video/BVxxx" -o ./out   # 端到端：转写 + 摘要
v2s run ./本地视频.mp4 -o ./out --no-summary               # 只转写
v2s resume ./out                                          # 断点续跑 / 补摘要
v2s doctor [--fix]                                        # 环境自检 / 自愈
v2s serve [--host 127.0.0.1] [--port 8321]                # 本地 Web 服务
```

`v2s run` 参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `-o, --output` | （必填） | 输出目录（即任务目录） |
| `--language` | 自动 | 语言代码（zh/en/…），缺省自动检测 |
| `--hotwords` | 无 | 热词，逗号分隔（提升专有名词识别） |
| `--chunk-seconds` | 600 | 分块长度（秒） |
| `--overlap` | 5 | 重叠带宽度（秒），消除边界识别损伤 |
| `--no-summary` | 关 | 只转写，不摘要 |

退出码：`0` 成功；`1` 运行错误（任务 failed）；`2` 环境缺失（自检失败，未创建/改动任何任务产物）。

## 输出产物

任务目录（CLI 的 `-o` 目录 / Web 的 `~/.videosummary/jobs/<job_id>/`）布局一致：

```
<任务目录>/
├── job.json            # 任务状态机（stage/progress/error/params）
├── source/             # 原始视频（URL 任务）
├── audio.wav           # 归一化音频（16k 单声道）
├── chunks/             # 分块 wav + 块元数据
├── asr/                # 逐块识别缓存（签名一致才复用）
├── transcript.json     # 句级时间戳结构化逐字稿
├── transcript.txt      # 可读逐字稿（[HH:MM:SS] 每句一行）
├── summary/            # map-reduce 片级缓存 + summary_key
└── summary.md          # 六段式摘要（概览/要点/脉络/细节/观点/行动）
```

**续跑语义**：`resume` 按签名机制复用缓存——source/audio/chunk 不变不重下重切，ASR 逐块缓存命中不重转，摘要 key（转写哈希 + 模型/模板签名）一致不重生成；summary.md 缺失或失效时自动只补摘要。运行参数随任务持久化，resume 一律沿用原参数。

## 配置（可选，仅摘要需要）

`~/.videosummary/config.toml`：

```toml
[llm]
base_url = "https://api.minimax.cn/v1"   # 任意 OpenAI 兼容接口
api_key  = "sk-…"
model    = "MiniMax-M3.1-Flash"
# 可选：timeout_seconds = 60  max_retries = 3  max_tokens = 4096  map_workers = 4
```

留空则跳过摘要阶段，只产出逐字稿。api_key 只进 HTTP 头，**不写入任何产物与日志**。环境变量 `VIDEOSUMMARY_LLM_BASE_URL` / `VIDEOSUMMARY_LLM_API_KEY` / `VIDEOSUMMARY_LLM_MODEL` 优先于配置文件。

## Web 服务与安全边界

`v2s serve` 启动本地服务（默认 `http://127.0.0.1:8321`）：网页提交 URL 任务，SSE 实时推送阶段进度（下载→归一化→分块→转写→摘要），完成后在线查看逐字稿与摘要。

- 服务**无认证，仅接受回环监听**：`--host` 只接受 `127.0.0.1`/`localhost`/`::1`，请勿暴露到局域网/公网
- Web 端只接受 http/https URL（本地文件请用 CLI `v2s run`）
- 单 Worker 串行执行，任务按提交顺序排队
- 服务重启后，未完成任务自动标记「服务重启中断」，页面上点「重试 / 续跑」即可从断点继续
- 已完成的摘要若损坏/失效（六段不完整或缓存键不符），页面会显示「补摘要」入口

## 环境自检与自愈

`v2s doctor` 逐项检测：Python ≥3.10、ffmpeg/ffprobe、yt-dlp、funasr/torch（按**选定解释器**口径子进程探测）、摘要模板、LLM 配置（可选，不影响退出码）。全部就绪退出码 `0`，有缺失退出码 `2`。

工具检测顺序：`VIDEOSUMMARY_FFMPEG` / `VIDEOSUMMARY_FFPROBE` / `VIDEOSUMMARY_YTDLP` 环境变量 → `PATH` → `~/.cache/videosummary/bin` → 旧 skill 缓存。`--fix` 按随包制品清单（URL/版本/sha256/size）下载校验后原子落盘，失败不留半写产物、不覆盖已有工具。

注意：`--fix` 的幂等跳过只看「目标文件已存在」，不校验其可用性/版本/校验和；若缓存中的工具损坏，请手动删除对应文件后重跑 `v2s doctor --fix`。

funasr/torch 体积大（约 2GB）不自动安装：缺失时给出 venv 引导命令；当前解释器缺 funasr 而候选 venv 具备时，`run`/`resume` 会 fail fast 并打印可直接执行的重启命令。首次转写会自动下载 SenseVoiceSmall 模型（约 1GB）。

`run`/`resume` 启动时按**本次实际执行的阶段集**做轻量自检：纯补摘要/全缓存复用不检查 ffmpeg 与 funasr；缺所需工具时 fail fast（退出码 `2`），不创建/改动任何任务产物。

## 开发与测试

```bash
# 全量自动化验收（79 用例：分块/合并/续跑/摘要/环境/Web API/SSE/安全边界）
PYTHONPATH=src python -m unittest discover -s tests        # 完整依赖环境
python -m compileall -q src tests                          # 语法检查
```

测试全部走构造注入（fake pipeline/ASR/LLM），无 monkeypatch，不触网、不依赖真实模型。仓库工作流程（设计评审→编码→代码评审→验收评审→推送门禁）见 [docs/review/REVIEW_PROCESS.md](docs/review/REVIEW_PROCESS.md)。

## License

MIT
