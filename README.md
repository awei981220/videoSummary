# videoSummary

把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 结构化摘要**。
转写全程本地运行（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 OpenAI 兼容 LLM API（可留空）。

```bash
v2s run "https://www.bilibili.com/video/BVxxx" -o ./out
v2s run ./本地视频.mp4 -o ./out --no-summary
v2s resume ./out
```

设计与路线图见 [docs/DESIGN.md](docs/DESIGN.md)。当前进度：M2（map-reduce 摘要）已实现并通过代码评审；M3（CLI 完善 + 环境自检）待启动。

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
