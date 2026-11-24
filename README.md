# videoSummary

把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 结构化摘要**。
转写全程本地运行（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 OpenAI 兼容 LLM API（可留空）。

```bash
v2s run "https://www.bilibili.com/video/BVxxx" -o ./out
v2s run ./本地视频.mp4 -o ./out --no-summary
v2s resume ./out
v2s doctor          # 环境自检：逐项报告 OK/缺失与修复建议
v2s doctor --fix    # 自动下载修复缺失的 ffmpeg/ffprobe/yt-dlp
v2s serve           # 本地 Web 服务（http://127.0.0.1:8321）：提交任务、看进度、读结果
```

设计与路线图见 [docs/DESIGN.md](docs/DESIGN.md)。当前进度：M1（内核）/M2（map-reduce 摘要）已验收上库；M3（CLI 完善 + 环境自检自愈 + 打包）进行中。

## 环境自检与自愈（M3）

`v2s doctor` 逐项检测：Python ≥3.10、ffmpeg/ffprobe、yt-dlp、funasr/torch（按**选定解释器**口径子进程探测）、摘要模板（包数据）、LLM 配置（可选，不影响退出码）。全部就绪退出码 `0`，有缺失项退出码 `2`。

工具检测顺序：`VIDEOSUMMARY_FFMPEG` / `VIDEOSUMMARY_FFPROBE` / `VIDEOSUMMARY_YTDLP` 环境变量 → `PATH` → `~/.cache/videosummary/bin` → 旧 skill 缓存。`--fix` 按随包制品清单（URL/版本/sha256/size）下载校验后原子落盘，失败不留半写产物、不覆盖已有工具。

注意：`--fix` 的幂等跳过只看「目标文件已存在」，不校验其可用性/版本/校验和；若缓存中的工具损坏，请手动删除对应文件后重跑 `v2s doctor --fix`。

funasr/torch 体积大（约 2GB）不自动安装：缺失时给出 venv 引导命令；当前解释器缺 funasr 而候选 venv 具备时，`run`/`resume` 会 fail fast 并打印可直接执行的重启命令。

`run`/`resume` 启动时按**本次实际执行的阶段集**做轻量自检：纯补摘要/全缓存复用不检查 ffmpeg 与 funasr；缺所需工具时 fail fast（退出码 `2`），不创建/改动任何任务产物。

## Web 服务（M4）

`v2s serve` 启动本地服务（默认 `http://127.0.0.1:8321`）：网页提交 B 站等 URL 任务，SSE 实时推送阶段进度，完成后在线查看逐字稿与摘要。任务存放于 `~/.videosummary/jobs/<job_id>/`，与 CLI 产物布局一致，可互相 `resume` 续跑。

安全边界：服务无认证，**仅接受回环监听**（`--host` 只接受 `127.0.0.1`/`localhost`/`::1`）；Web 端只接受 http/https URL（本地文件请用 CLI）。服务重启后，未完成任务标记为「服务重启中断」，在页面上点重试即可续跑。

## 配置（可选）

`~/.videosummary/config.toml`：

```toml
[llm]
base_url = ""   # OpenAI 兼容接口，如 https://api.moonshot.cn/v1
api_key  = ""
model    = ""
# 可选：timeout_seconds = 60  max_retries = 3  max_tokens = 4096  map_workers = 4
```

留空则跳过摘要阶段，只产出逐字稿。配置 LLM 后：`v2s run` 自动产出六段式 `summary.md`；已完成的旧任务可用 `v2s resume <目录>` 补摘要（`--no-summary` 跑过的任务需用 `v2s run` 同源重跑并去掉该开关）。api_key 不会写入任何任务产物或日志。环境变量 `VIDEOSUMMARY_LLM_BASE_URL` / `VIDEOSUMMARY_LLM_API_KEY` / `VIDEOSUMMARY_LLM_MODEL` 优先于配置文件。
