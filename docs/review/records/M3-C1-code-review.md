# M3 Gate C R1 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `d52addb`：M3 `doctor`/`--fix`/阶段集自检/包数据/制品清单 |
| 基线 | `M3-C1-baseline.md`；设计 v1.10 `b0b1aa3f…` |
| 轮次 | **M3-C1 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：1 Blocker（全新 URL `source_dir` 未定义）+ 1 Major（POSIX `--fix` 无可执行位）+ 3 Minor |

## 1. 阻断项

### CR-M3-01 [Blocker] 全新 URL/缺失本地文件路径引用未定义的 `source_dir`

- **依据**：`src/videosummary/pipeline.py:293` 原句 `media, source_info = ingester.fetch(source, source_dir)`；`source_dir` 只在 `_assess_artifacts()` 内局部定义（`:108`），`run_pipeline()` 作用域没有它。
- **观察**：本地 fixture 已存在 → `assessment.media` 非空，不进入 `media is None` 分支，所以 62 个测试全过；全新 URL（或本地源文件不存在）必然进入该分支并抛 `NameError`。最小复现：

  ```text
  run_pipeline('https://example.com/video', out,
               audio_backend=Dummy(), segmenter=Dummy(), asr_backend=Dummy(),
               tool_locator=lambda name: f'/fake/{name}')
  → NameError: name 'source_dir' is not defined
  ```

- **影响**：D-15 的主路径 `v2s run <URL>` 在下载开始前崩溃；M3 B 场景② 若选短视频 URL 会失败。由于 `Job.create` 已在此之前执行，还会留下 `job.json`（后续失败），与“环境缺失不写产物”无关，但任务已建。
- **请求动作**：在 `run_pipeline()` 内、`ingester.fetch` 前定义 `source_dir = output / "source"`；补一个全新 URL 的 `run_pipeline` 用例（可注入 fake ingester 或 mock `YtDlpIngester.fetch`），断言不再 `NameError`。
- **状态**：`OPEN`

## 2. Major

### CR-M3-02 [Major] POSIX（macOS/Linux）`--fix` 落盘的工具没有可执行位

- **依据**：`src/videosummary/deps.py:240-242` 原句 `staged.write_bytes(data); os.replace(staged, target)`；没有 `os.chmod`。`tools_manifest.toml:31-69` 明确提供 `macos-amd64`/`macos-arm64` 条目。
- **观察**：`write_bytes` 在 POSIX 上创建 0666&umask（通常 0644）文件；`locate_tool` 只查 `is_file`（`:96-97`），`doctor` 会报 OK，但实际执行 `ffmpeg`/`ffprobe`/`yt-dlp` 会 `Permission denied`。用 `platform="macos-amd64"` + fake downloader 复现：

  ```text
  fixed=['ffmpeg']; mode=0o666; exec=False; is_file=True
  ```

  现有 `test_doctor.py` 的 `--fix` 用例固定 `platform="windows-amd64"`（`:270`），无法发现。
- **影响**：M3 声称的 macOS 自愈路径不可用；Windows 真实验收无法覆盖。
- **请求动作**：POSIX 在 `os.replace` 前（或后）对 `staged`/`target` `os.chmod(0o755)`；补 mac/linux fake 用例断言 `S_IXUSR`；Windows 保持 `.exe` 行为。
- **状态**：`OPEN`

## 3. Minor

### CR-M3-03 [Minor] `test_same_source_accepted_and_params_updated` 吞掉所有异常，掩盖了 CR-M3-01

- **依据**：`tests/test_pipeline_guard.py:33-42` 原句 `try: run_pipeline(...) except Exception: pass`；随后只断言 `chunk_seconds` 已更新。
- **观察**：该用例走 URL 分支，本应触发 `source_dir` NameError；`except Exception: pass` 让测试通过，形成“测试绿但 URL 主路径坏”的假象。
- **影响**：核心回归未被捕获；后续同类错误仍可能漏过。
- **请求动作**：收窄为预期异常（或明确 fake ingester 成功路径），补全新 URL 成功用例；不得 `except Exception: pass`。
- **状态**：`OPEN`（Minor）

### CR-M3-04 [Minor] `doctor` 的 Python ≥3.10 检查只看当前进程，不看选定解释器

- **依据**：`src/videosummary/doctor.py:202` 原句 `vi = sys.version_info`；`:228` 才记录 `report.selected_interpreter`。选定解释器可能是旧 venv 的 3.9，而 doctor 报告当前 3.14 OK。
- **观察**：M3 已把 funasr 检查切到选定解释器；Python 版本检查没有同步，可能给“可运行”的错误结论。
- **影响**：解释器口径不一致；旧 venv 版本过低时 doctor 误导。
- **请求动作**：对选定解释器执行 `--version`/`sys.version_info` 子进程检查并报告，或明确 Python 项只针对当前进程并在报告里写清。
- **状态**：`OPEN`（Minor）

### CR-M3-05 [Minor] `fix_tools` 对“已存在目标”只跳过、不校验，损坏工具无法被 `--fix` 修复

- **依据**：`src/videosummary/deps.py:220-222` 原句 `if target.is_file(): ... continue`。
- **观察**：目标文件存在但半写/旧版本/不可执行时仍被当作“已就绪”，doctor 也只查 `is_file`；`--fix` 不会重装。与“失败清理、不覆盖已有**可用**工具”的契约相比，缺少“可用性”判定。
- **影响**：用户遇到坏缓存时 `--fix` 无效果，只能手动删文件。
- **请求动作**：至少校验可执行/版本（或提供 `--force`）；若不实现，文档明确“存在即跳过，坏文件需手动删除”。
- **状态**：`OPEN`（Minor）

## 4. 通过项

- `doctor` 的检测项、OK/缺失报告、LLM 可选/非阻断、退出码 0/2、api_key 不输出，结构正确。
- `--fix` 契约：manifest 制品/版本/sha256/size/archive_member、临时文件+校验+`os.replace`、失败清理、不覆盖、同 URL 合并、Windows 真实下载证据齐全。
- 阶段集启动自检：纯补摘要不查 ffmpeg/funasr；环境缺失 fail fast 在 `output.mkdir`/`Job.create` 前；注入缝完整。
- prompts 包数据、`pyproject` package-data、模板解析顺序、工具环境变量/解释器选择已落地。
- 62 个测试通过；M1/M2 回归包含在内；compileall 通过。
- `tools_manifest` 实际 sha256/size 与 `manifest-verification.md` 的 Windows 真实下载证据一致；mac 条目有实测值（但被 CR-M3-02 卡住）。

## 5. 结论与下一动作

- 阻断项：Blocker 1（CR-M3-01），Major 1（CR-M3-02），Minor 3（CR-M3-03/04/05）。
- 结论：**M3 Gate C R1 不通过**；不得进入 M3 Gate A。
- 下一动作：
  1. 编码方修复 `source_dir`、POSIX chmod，补全新 URL 与 mac fake 用例；
  2. 提交 `M3-C1-code-response.md`；
  3. 进入 **M3-C2**，只复核这三项及修改引入的回归。
- 若 M3-C3 仍不通过：按流程输出分歧摘要，不自动进入第 4 轮。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| M3-C1 | 2026-11-24 | `d52addb` | 不通过 | Blocker 1（CR-M3-01）；Major 1（CR-M3-02） | 修复后 M3-C2 |
