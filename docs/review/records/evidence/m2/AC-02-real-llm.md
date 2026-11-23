# M2 真实 LLM 验收记录（AC-02 / §6.2B 人工验收单）

> 提交方：编码方 ｜ 日期：2026-11-23 ｜ 对应验收单：`docs/DESIGN.md` v1.7 §6.2B（验收执行时为 v1.6，v1.7 仅 §4.3 措辞澄清，§6.2B 语义未变）
> 任务目录：`.acceptance/m1/bv1c-out/`（M1 已验收真实视频任务，BV1cAyYzxEaT，810.453s，375 句）

## 1. 输入

- **任务目录**：`.acceptance/m1/bv1c-out/`（M1 Gate A 已验收，`stage=done`、`params.summarize=true`、无 `summary.md` → 命中“done + 缺摘要自动补”契约）
- **LLM 配置**（人工指定，2026-11-23）：`base_url=https://api.minimax.cn/v1`，`model=MiniMax-M3.1-Flash`，api_key 配置于 `~/.videosummary/config.toml`（不落库、不进证据）；`max_tokens=16384`（见 §5 备注）
- **运行环境**：`~/.cache/video-to-summary/venv`（Python 3.13.13），补装项目已声明依赖 httpx 0.28.1

## 2. 命令与过程

```text
PYTHONPATH=src python -m videosummary.cli resume .acceptance/m1/bv1c-out
# → 上游 source/audio/chunks/asr 全部复用（mtime 不变，未重跑识别）
# → [摘要] map-reduce 摘要中… → [摘要] 摘要完成：summary.md → done
# 实测：2 片（2995 + 2287 字符），真实 LLM 调用 3 次（2 map + 1 reduce），全程约 100s
```

## 3. 期望 → 实际 → 判定

| 验收点 | 期望 | 实际 | 判定 |
|---|---|---|---|
| 产出 summary.md | resume 补摘要成功 | `stage=done`，`summary.md` 落盘（原子写，无 .tmp 残留） | ✅ |
| 六段式 | 六个二级标题齐全、顺序固定 | `validate_sections` True；概览/要点（7 条）/脉络/细节/观点/行动均非空 | ✅ |
| 脉络与逐字稿对应 | 人工抽查时间段标注 | `[00:01:25]` 英伟达跌 14% ↔ transcript `[00:01:26] 英伟达大跌百分之十四`（含 103.1% 营收佐证 `[00:01:35]`）；`[00:08:01]` 黄金定投区间 ↔ `[00:08:01] 伦敦金三千五到四千定投区间` | ✅ |
| run.json 记 model | model 记录且无密钥 | `llm_model="MiniMax-M3.1-Flash"`；全任务目录扫描 api_key 前缀零命中 | ✅ |
| 密钥不落盘 | 任何产物无 api_key 明文 | `job.json`/`run.json`/`summary/`（partial + summary_key.json）/transcript 均无密钥 | ✅ |
| 断点续跑 | 上游产物零重做 | resume 日志显示复用媒体/audio/chunks/ASR 缓存，仅执行摘要阶段 | ✅ |

## 4. 产物清单（本目录）

- `summary.md`：真实 LLM 产出的六段式摘要（MiniMax-M3.1-Flash）
- `run.json`：运行清单（含 `llm_model`，无密钥）
- `job.json`：最终任务状态（done）

## 5. 备注

- **reasoning 模型的 max_tokens 教训**：MiniMax-M3.1-Flash 为推理模型，默认 `max_tokens=4096` 时输出预算被 reasoning 耗尽（`finish_reason=length`、`content` 为空）。已在 `_http_chat` 增加空内容分支：报“LLM 返回空内容（finish_reason=length）：输出预算被思考（reasoning）耗尽，请调大 [llm] max_tokens”，本次验收用 `max_tokens=16384` 通过。该行为修复已随本轮提交入库。
- 空段写“无”在本视频六段均有内容，未触发；空段/残缺段的自动化判定由 `tests/test_summarize.py::test_empty_section_rejected` 覆盖。
