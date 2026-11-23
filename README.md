# videoSummary

把视频 URL 或本地音视频文件变成**带句级时间戳的逐字稿 + 结构化摘要**。
转写全程本地运行（FunASR SenseVoiceSmall，CPU 可用），只有摘要走 OpenAI 兼容 LLM API（可留空）。

```bash
v2s run "https://www.bilibili.com/video/BVxxx" -o ./out
v2s run ./本地视频.mp4 -o ./out --no-summary
v2s resume ./out
```

设计与路线图见 [docs/DESIGN.md](docs/DESIGN.md)。当前进度：M1（pipeline 内核 + 重叠分块）。

## 配置（可选）

`~/.videosummary/config.toml`：

```toml
[llm]
base_url = ""   # OpenAI 兼容接口，如 https://api.moonshot.cn/v1
api_key  = ""
model    = ""
```

留空则跳过摘要阶段，只产出逐字稿。注意：摘要属 M2 里程碑，M1 阶段**无论是否配置 LLM 都跳过摘要**并明确提示；M2 起配置后可用 `v2s resume` 补齐摘要。
