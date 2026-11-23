# R3 代码合规评审报告（Gate C）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `c3597743` 代码基线（`src/**`、`tests/**`、`README.md`、`pyproject.toml`） |
| 基线 | 38 个文件 SHA-256，见 `R3-baseline.md` |
| 轮次 | R3 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（Gate C） |
| 结论 | **Gate C 通过**：CR-11/12/13/14 全部关闭，36 个用例通过；**整体 M1 仍不能宣布完成**，因为 Gate A 的 AC-01 尚未提交 |

## 1. 范围与方法

- 复核 R2 的 CR-11–CR-14，并检查修复引入的回归。
- 运行完整测试（完全权限，仅执行测试）：`36 passed`；`compileall` 退出码 0。
- 抽查 R2 证据的三个场景：截断块、ASR 缓存、损坏 `audio.wav`。
- 额外用真实 ffprobe 验证：WAV 头声明 10s、数据截断到 1/3 时，probe 返回 3.33s，sidecar 的块时长校验可以识别。
- 本轮未修改 `src/**`、`tests/**`、`docs/DESIGN.md`、`pyproject.toml`、`README.md`。

## 2. R2 发现复核

| Finding | 状态 | 复核依据 | 说明 |
|---|---|---|---|
| CR-11 上游 dirty 不使 ASR 缓存失效 | `CLOSED` | `models.py:59-66`（`chunk_hash`）；`funasr_local.py:107-121`（`_load_cache` 校验块内容哈希）；`funasr_local.py:155`（写缓存时记录哈希）；`test_asr_cache.py` 3 用例 | 块内容变化 → `chunk_hash` 不一致 → 未命中；R2 的 `asr_cache_stale.py` 场景已被 `test_chunk_content_change_invalidates_cache` 覆盖。 |
| CR-12 sidecar 不校验块自身音频 | `CLOSED` | `fixed_overlap.py:33-51`（`audio_hash`/`chunk_duration`）；`fixed_overlap.py:108-141`（现场 probe 块自身，时长与窗口吻合）；`fixed_overlap.py:166-173`（写入 sidecar）；`test_segment_cache.py` 12 用例 | 截断块 probe 3.2s ≠ 窗口 100s → 失效；不可解码 → 失效；真实 ffprobe 截断 WAV 也能识别。 |
| CR-13 损坏 audio.wav 直接 FAILED | `CLOSED` | `pipeline.py:114-121`（probe 异常 → `duration=0`）；`pipeline.py:147-154`（force 重归一化）；`audio/ffmpeg.py:53-73`（tmp + `os.replace` 原子写）；`test_pipeline_resume.py` 3 用例 | 损坏产物不再让任务永久失败；半写文件不会留下。 |
| CR-14 source 相对/绝对路径误报 | `CLOSED` | `pipeline.py:39-45`（`_normalize_source`）；`pipeline.py:82`（归一化后比较）；`test_pipeline_guard.py::test_relative_and_absolute_path_treated_as_same_source` | 同一本地文件的不同写法视为同一 source。 |
| CR-01 续跑参数/旧块错配 | `CLOSED` | `jobs.py:22,60-72`；`fixed_overlap.py:98-141`；`pipeline.py:121-154` | 参数持久化 + sidecar + 块内容哈希形成完整失效链。 |
| CR-07 resume 阶段/选项 | `CLOSED` | `pipeline.py:114-171`；`cli.py:58-74` | 损坏音频恢复、按实际阶段推进、resume 读取 params。 |
| CR-09 测试覆盖 | `CLOSED` | 9 个测试文件/辅助文件，36 用例；`R3-baseline.md` §2 | 单测覆盖 R1/R2 的回归路径；端到端 AC-01 另行处理。 |
| 其他 R1 项 | `CLOSED` | CR-02/03/04/05/06/08/10 见 R2 报告；本轮未回退 | 3.10 真机验证仍是残留风险，不阻断。 |

## 3. 回归检查

- **非目标**：未引入 Web 多用户、GPU、说话人分离、字幕导出、翻译、云 ASR、任务多并发；无新增运行时依赖。
- **接口**：五个 Protocol 与 Segmenter 四方法保持；`pipeline` 支持注入 `audio_backend`/`segmenter`/`asr_backend`，便于测试与后续替换。
- **M1 摘要**：仍为跳过桩并给出提示，未误调 M2 实现。
- **原子性**：`job.json` 仍为 tmp + `os.replace`；`audio.wav` 新增原子写。
- **测试**：36 passed（完全权限）；`workspace-write` 下仍因 `tempfile` 临时目录 DACL 出现 11 个环境失败，已在 `R3-baseline.md` §2 说明，不是断言失败。

## 4. 非阻断残留

| 项 | 说明 | 处理建议 |
|---|---|---|
| Python 3.10 的 tomli 分支 | 代码/条件依赖已就位，但本机无 3.10 解释器 | M3/CI 增加 3.10 安装/导入检查 |
| 测试临时目录策略 | `workspace-write` 下 `tempfile` 子目录不可用 | AC-01 固定完全权限执行，或测试改用工作区临时目录 |
| 真实 ffmpeg/yt-dlp/FunASR 路径 | 本轮未跑真实媒体 | 归入 Gate A 证据 |

## 5. 验收影响（Gate A）

### AC-01 [Blocker] M1 端到端证据仍未提交

- **依据**：`docs/DESIGN.md:208-223`（M1 验收单）；`R2-code-response.md:37`（fixture 未提交）。
- **观察**：
  - 没有 §6.1A 的 1205s 合成 fixture + mock ASR 端到端用例；
  - 没有 §6.1B 的真实 B 站视频 URL、`job.json`/`run.json`/`transcript.txt` 590–610s 证据；
  - `tests/fake_backends.py` 只是注入式单测辅助，不等于 §6.1A 的 fixture。
- **影响**：Gate C 可以通过，但 Gate A 不能启动，M1 整体不能宣布完成。
- **请求动作**：补 §6.1A/§6.1B 证据后走 Gate A 验收；这不需要重开 Gate D/C，也不消耗第 4 轮。
- **状态**：`OPEN`（Gate A Blocker）

## 6. 结论与下一动作

- 阻断项统计（Gate C）：Blocker 0，Major 0，Minor 0，Advisory 0。
- 结论：**Gate C 通过**。代码/设计终评均通过。
- 总体状态：**M1 未完成**——不是代码门失败，而是 Gate A 的 AC-01 缺证据。
- 下一动作：
  1. 编码方补 AC-01（fixture + 真实视频证据）；
  2. 评审方按 Gate A 验收单核对，不再自动开 Gate D/C 第 4 轮；
  3. 通过后才进入 R-16 的推送申请与人工确认。
- 本轮没有未决的设计/代码分歧，因此**不输出分歧摘要**；AC-01 是缺证据，不是双方对条款的理解冲突。

## 7. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| R1 | 2026-11-23 | 28 文件哈希 | 不通过 | 4 | 编码方修复 |
| R2 | 2026-11-23 | `2f0ebbbb` + 34 文件哈希 | 不通过 | 3（CR-11/12/13） | 修 CR-11/12/13，进入 R3 |
| R3 | 2026-11-23 | `c3597743` + 38 文件哈希 | **通过（Gate C）** | 0 | 补 AC-01，走 Gate A |
