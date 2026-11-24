# M3 Gate A 验收证据（§6.3B 两场景）

> 日期：2026-11-24（Asia/Shanghai）
> 验收基线：`bfed60a`（origin/main）；执行人：编码方（按人工验收单逐步执行）
> 设计依据：docs/DESIGN.md v1.10 §6.3B

## 场景①：干净 venv + 保留工具缓存 + 纯 resume

| 步骤 | 命令 | 结果 | 证据 |
|---|---|---|---|
| 干净 venv 安装 | `python -m venv venv-clean` → `pip install .`（venv 内无 funasr/torch） | 成功，安装 typer/httpx/jinja2 等 21 包 + videosummary 0.1.0 | 本文件 |
| doctor | `venv-clean/Scripts/v2s.exe doctor` | **exit 0**，7 项全 OK；funasr 按选定解释器口径报告（当前无、旧 skill venv 有），附重启命令提示；工具命中旧 skill 缓存（§7.1 第④级） | `s1-doctor.txt` |
| resume | `venv-clean/Scripts/v2s.exe resume .acceptance/m1/bv1c-out` | **exit 0**；媒体/audio/ASR 全缓存复用，`summary_key` 一致复用 summary.md，产物布局与源码运行一致 | `s1-resume.txt` |

判定：**达成期望**（doctor 按选定解释器口径、resume exit 0、产物布局一致）。

## 场景②：清工具缓存 + 自愈 + `v2s run` 端到端（Windows 真实下载）

**环境构造**：本机工具仅存在于旧 skill 缓存（§7.1 第④级），为使「缺失 → 自愈」链路可被真实演示，以沙箱 HOME（`.acceptance/m3/gate-a/s2-home`，含 config.toml 副本）模拟无旧缓存的干净机器；全程在**选定解释器**（旧 skill venv python 3.13.13，`PYTHONPATH=src` 等效安装）下执行，doctor 与 run 同一口径（符合 v1.10 解释器前提）。

| 步骤 | 命令 | 结果 | 证据 |
|---|---|---|---|
| 前置 doctor | `doctor`（沙箱 HOME） | **exit 2**：ffmpeg/ffprobe/yt-dlp 缺失 + `--fix` 建议；funasr/prompts/llm OK（符合预期状态，DR-M3-10） | `s2-doctor-before.txt` |
| `--fix` 首次尝试 | `doctor --fix`（7897 代理） | 代理断连失败（收到 22.4MB/114.8MB），临时文件已清理、无半写产物、报错含手动指引 —— 失败路径行为符合 §4.5 契约 | `s2-fix-attempt1.txt` |
| `--fix` 重试 | 同上 | **成功**：ffmpeg/ffprobe 9.0.2-essentials（gyan zip 真实下载 + sha256/size 校验 + 提取落盘）、yt-dlp 2026.10.26；**内置复检 exit 0**，7 项全 OK，工具命中新缓存 `s2-home/.cache/videosummary/bin` | `s2-fix.txt` |
| 端到端 run | `run .acceptance/m3/gate-a/fixture.wav -o s2-run-out`（10s 正弦 WAV；`MODELSCOPE_CACHE` 指向真实模型缓存） | **exit 0**：归一化（`--fix` 安装的 ffmpeg）→ 分块 → FunASR 真实转写 → MiniMax 真实摘要（HTTP 200）→ `transcript.txt`/`transcript.json`/`summary.md`/`run.json` 齐全 | `s2-run.txt` |

补充说明：

- fixture 为无声正弦音频，ASR 结果为 0 句属预期；summary.md 六段齐全、空段写「无」。
- `s2-run.txt` 与 `run.json` 已 grep 核对：**无 api_key 明文**（`sk-api` 计数 0）。
- AD-M3-C2-02（真实下载 + 选定解释器 run 端到端）由此闭环；AD-M3-C2-01（POSIX `S_IXUSR`）仍需 macOS 宿主实测，本机为 Windows。

判定：**两场景均达成期望，M3 Gate A 通过**（Windows 范围；macOS 实测项按 C2 Advisory 挂起）。
