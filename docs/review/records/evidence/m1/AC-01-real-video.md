# M1 真实视频验收记录（AC-01 / §6.1B 人工验收单）

> 提交方：编码方 ｜ 日期：2026-11-23 ｜ 对应验收单：`docs/DESIGN.md` v1.2 §6.1B
> 运行目录：`.acceptance/m1/bv1c-out/`（音频/视频等大产物不入库，仅文本证据归档于本目录）

## 1. 输入

- **视频 URL**：https://www.bilibili.com/video/BV1cAyYzxEaT （人工指定，获取时间 2026-11-23）
- **视频信息**：标题《英伟达财报…》（B 站，科技/财经类），元数据时长 **810.453s ≈ 13.5 分钟**（≥10 分钟，满足验收前提）
- **视频选型说明**：首个候选 BV1asyGzSEUE 因未登录仅可下载 180s 试看流被放弃（其 1415s 完整流需登录态）；改用本视频（匿名可获取完整流，实测下载 342MB mp4 / 归一化 810.5s WAV）

## 2. 环境

| 项 | 值 |
|---|---|
| OS | Windows-11-10.0.26300-SP0 |
| Python | 3.13.13（`~/.cache/video-to-summary/venv`，依 §7 环境契约 MVP 复用） |
| FunASR / torch | 1.4.28 / 2.15.0+cpu |
| ffmpeg/ffprobe/yt-dlp | `~/.cache/video-to-summary/bin/`（便携缓存） |
| LLM | 未配置（M1 摘要按设计跳过） |

## 3. 命令与过程

```text
# 首跑（Run 1）
PYTHONPATH=src python -m videosummary.cli run "https://www.bilibili.com/video/BV1cAyYzxEaT" -o .acceptance/m1/bv1c-out
# → 下载+归一化+切块完成后，TRANSCRIBING 阶段人为 kill（进程终止，模拟 Ctrl+C/掉电）
# 中断时观测：stage=transcribing，error=None，asr/ 为空，无 transcript

# 续跑（Run 2）
PYTHONPATH=src python -m videosummary.cli resume .acceptance/m1/bv1c-out
# → 复用 source.mp4 / audio.wav / chunks（mtime 不变），重转两块，done

# 缓存复用验证（Run 3）：删除 asr/chunk_0001.json + transcript.* + run.json 后再次 resume
# → 块 0 缓存直接复用（mtime 不变），仅重转块 1，done
```

## 4. 期望 → 实际 → 判定

| 验收点 | 期望 | 实际 | 判定 |
|---|---|---|---|
| 端到端完成 | 任务最终 `done` | Run 2/3 均 `stage=done, error=None`（见 `job.json`） | ✅ |
| 断点续跑 | 中断后 resume 不重复下载/归一化/切块 | `source.mp4`、`audio.wav`、`chunk_0000/0001.wav` 的 size+mtime 在 Run 2 前后逐字节一致（`pre-resume-mtimes.txt` 对比记录） | ✅ |
| 块级缓存 | 仅失效块重转 | Run 3 中 `asr/chunk_0000.json` mtime 保持 `1795407348` 不变，仅块 1 重转（日志 `识别完成，共 381 句`） | ✅ |
| 600s 边界完整 | 590–610s 句子完整连续，无半句/缺段 | 跨界句 `[599.74-600.65] 这个因人而异，` 完整保留（出自块 0 信任区）；`[600.85-604.33]` 起由块 1 接续；585–615s 共 13 句连续无断档（见 `transcript-585-615s.txt`） | ✅ |
| 无缺口/无重复 | 合并按信任区去重 | 全稿 375 句（两块原始 381 句，重叠带 6 句被信任区过滤）；全时间轴相邻句间隔无 >10s 缺口 | ✅ |
| M1 摘要行为 | 跳过并明确提示 | 日志：`[摘要] LLM 未配置，跳过摘要（M2 起配置后可用 resume 补齐）` | ✅ |

## 5. 产物清单（本目录）

- `job.json`：最终任务状态（done，params 已持久化）
- `run.json`：运行清单（环境、参数、分块签名）
- `transcript-585-615s.txt`：600s 边界逐句片段（含起止浮点秒）
- `pre-resume-mtimes.txt`：Run 2 前的产物时间戳记录（与 Run 2 后一致，证明上游未重做）

## 6. 备注

- Run 1 中断时 `asr/` 为空（模型加载阶段被 kill），故 Run 2 重转了两块；块级缓存复用由 Run 3 单独证明。
- ASR 实测 RTF≈0.032–0.045（CPU），810s 音频全量转写约 33s。
- §6.1A 自动化 fixture（合成音频 + mock ASR 的 pytest 用例）尚未提交，建议另行补齐后再申请 Gate A 正式验收。

## 修订说明

- **2026-11-23（R2 整改，AR-03）**：上一条“§6.1A fixture 尚未提交”为提交当时（2026-11-23 早些时候）的状态描述，保留原文以存历史；该 fixture 已于同日补齐——`tests/test_e2e_fixture.py`（unittest 编写、兼容 pytest 收集），含边界合并/续跑/参数变化重切与中断-续跑两个用例，详见同目录 `AC-01-automated-fixture.md`。
