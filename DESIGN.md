# videoSummary 设计文档（MVP v0.1）

> 状态：已确认 ｜ 2026-11-23
> 前身：Kimi skill「video-to-summary」（已验证技术链路，本设计为其项目化）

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
│  Pipeline 内核：ingest → normalize → │   ← M1
│  segment(重叠) → transcribe → summarize│
├────────┬────────┬────────┬──────────┤
│ Ingest │ Audio  │ ASR    │Summarizer│   ← 四个 Protocol 接口
│ 接口   │ 接口   │ 接口   │ 接口      │
└────────┴────────┴────────┴──────────┘
```

### 4.1 任务模型（文件系统即数据库）

```text
jobs/<job_id>/
├── job.json            # 状态机：queued → downloading → normalizing
│                       #   → segmenting → transcribing → summarizing → done/failed
│                       #   原子更新（写临时文件 + os.replace）
├── source/  audio.wav  chunks/  asr/     # 各阶段产物（断点续跑依据）
├── transcript.{txt,json}
└── summary.md
```

- 服务重启后扫描 jobs 目录，非终态任务可从最后完成的阶段恢复
- Web 进度推送用 SSE（单向、浏览器原生 EventSource、零前端框架）
- Worker 串行执行：ASR 吃满 CPU，排队即可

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

`Segmenter` 接口保留，v0.3 的 VAD 感知切分（静音点下刀）不动主干。

### 4.3 摘要 map-reduce（M2）

逐字稿按时间窗切片（~3000 字/片）→ 各片并行摘要（map）→ 合并成六段式结构化摘要（reduce）→ 模板放在 `prompts/`（jinja2，可替换）。LLM 未配置时跳过摘要并明确提示。

## 5. 项目结构

```text
videoSummary/
├── DESIGN.md                 # 本文档
├── pyproject.toml
├── README.md
├── src/videosummary/
│   ├── cli.py                # typer 入口（run / resume / serve）
│   ├── pipeline.py           # 状态机编排
│   ├── models.py             # Segment / ChunkPlan / ChunkResult / JobStage
│   ├── config.py             # ~/.videosummary/config.toml + 环境变量
│   ├── deps.py               # ffmpeg/yt-dlp 定位（PATH + 缓存 bin）
│   ├── ingest/   base / ytdlp / local
│   ├── audio/    ffmpeg      # probe / 归一化
│   ├── segment/  base / fixed_overlap   # ★ 重叠分块
│   ├── asr/      base / funasr_local    # ★ FunASR 后端
│   ├── summarize/ base / openai_compat  # ★ OpenAI 兼容摘要（LLM 留空）
│   ├── storage/  artifacts / jobs
│   └── transcript.py         # 逐字稿写出
└── tests/                    # 纯逻辑单测（不依赖 ffmpeg/模型）
```

## 6. 里程碑

| 里程碑 | 内容 | 验证标准 |
|---|---|---|
| **M1 内核** | pipeline 四阶段 + 重叠分块 + FunASR + 断点续跑 | B 站测试视频重跑，600s 边界"记录"二字完整保留 |
| **M2 摘要** | OpenAI 兼容 summarizer + map-reduce + 模板 | 同视频产出六段式 summary.md（LLM 配置届时指定） |
| **M3 CLI** | typer 命令完善 + 配置文件 + 环境自检自愈 | `v2s run` 一条命令端到端 |
| **M4 服务** | FastAPI + SSE + 无构建 Web 页 | 浏览器提交任务、看进度、读结果 |

## 7. 风险

1. **依赖体积**：torch+funasr 约 2GB，不走 pip 硬依赖；沿用"独立缓存 venv + 首次运行引导安装"思路（当前复用 `~/.cache/video-to-summary/venv`，M3 产品化为自带 bootstrap）
2. **长文摘要**：1 小时视频约 1 万字可直进上下文；更长走 map-reduce
3. **双平台**：ffmpeg/yt-dlp 下载逻辑已在 Windows 验证，macOS 路径待重测
