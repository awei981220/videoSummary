# M3-C1 Gate C 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M3-C1-code-review.md`（M3-C1，结论：不通过，1 Blocker + 1 Major + 3 Minor）
> 评审基线：`d52addb`；本轮修复基于评审提交 `768af9c` 之上
> 结论：**5 条 Finding 全部接受，无异议项**（CR-M3-02 的验证方式有一处说明，见下）

## 1. 逐条响应

| Finding | 结论 | 修改位置 | 验证 |
|---|---|---|---|
| CR-M3-01 [Blocker] 全新 URL 引用未定义的 `source_dir` | 接受并修改 | `pipeline.py:294-296`：`run_pipeline` DOWNLOADING 分支内定义 `source_dir = output / "source"`；同时新增 `ingester` 注入参数（与 `audio_backend` 等同一 D-08 模式），默认按 source 类型选 `YtDlpIngester`/`LocalFileIngester`，签名与 docstring 同步（`:212`、`:219-224`） | 新增 `tests/test_pipeline_guard.py::test_fresh_url_run_downloads_into_source_dir`：FakeIngester 记录调用，全新 URL 端到端跑到 `done`，断言 `ingester.calls == [(url, str(out/"source"))]`——该用例在修复前以 `NameError` 失败，修复后通过 |
| CR-M3-02 [Major] POSIX `--fix` 落盘无可执行位 | 接受并修改 | `deps.py::fix_tools`：新增 `chmod_fn: Callable[[Path,int],None] | None = None` 参数（默认 `os.chmod`）；`staged.write_bytes(data)` 后、`os.replace` 前，非 windows 平台执行 `chmod_fn(staged, 0o755)`；docstring 补契约说明 | 新增 `tests/test_doctor.py::test_posix_chmod_executable`：`platform="macos-amd64"` + recording `chmod_fn`，断言以 `0o755` 被调用一次、目标无 `.exe` 后缀且落盘成功 |
| CR-M3-03 [Minor] 吞异常用例掩盖 Blocker | 接受并修改 | `tests/test_pipeline_guard.py::test_same_source_accepted_and_params_updated` 重写：删除 `try/except Exception: pass`，注入 FakeIngester + 全套 Fake 后端走**成功路径**，断言 `txt.exists()` 且 `chunk_seconds == 300` | 该用例现在对流水线任何异常都直接失败，不再有吞异常窗口 |
| CR-M3-04 [Minor] Python 版本检查只看当前进程 | 接受并修改 | `doctor.py`：新增 `interpreter_version(interpreter)`（子进程 `-c "import sys; print(...)"`，`OSError/ValueError/SubprocessError` → None）；`check_environment`/`doctor` 新增 `version_probe` 注入缝；python 项改为**双口径**：先解析选定解释器（与 funasr 项共用同一次解析），当前 ≥3.10 且（selected==current 或探测为 None 或 ≥3.10）才 OK；selected 过低 → blocking 缺失 + 引导 hint；detail 同时报告两个解释器与版本 | 新增 `tests/test_doctor.py::test_python_selected_interpreter_version_checked`：注入 `version_probe=lambda p: (3, 9, 6)` → `[缺失] python`、exit 2、输出含 `3.9.6` 与 venv 路径；注入 `(3, 11, 9)` → `[OK] python`、exit 0、detail 含两个版本 |
| CR-M3-05 [Minor] `--fix` 存在即跳过、不校验可用性 | 接受并修改（采评审允许的**文档化**路线） | `deps.py` 模块 docstring 补：「幂等跳过只看目标文件存在，不校验可用性/版本/校验和；坏文件需手动删除后重跑 `v2s doctor --fix`」；README「环境自检与自愈」节同步补充同样说明 | 不新增 `--force`（避免扩大 CLI 面；评审请求动作明确允许文档化方案） |

**CR-M3-02 验证方式说明**：评审请求动作为「补 mac/linux fake 用例断言 `S_IXUSR`」。但本机与 CI 测试宿主为 Windows，`stat` 无 POSIX exec 位语义，`S_IXUSR` 断言在 Windows 上无法成立。改采等强验证：注入 recording `chmod_fn` 断言 `0o755` 调用事实（`chmod_fn` 缺省即 `os.chmod`，真实 POSIX 行为由默认路径保证）。若评审方认为必须在 POSIX 宿主实测 `S_IXUSR`，可作为 Gate A 场景②的附加检查项（mac 机器上做真实 `--fix` 时 `stat` 核对）。

## 2. 不接受项的理由

无。五条 Finding 全部接受。

## 3. 修改摘要（本轮，`768af9c` 工作区改动）

- `src/videosummary/pipeline.py`：`source_dir` 定义修复 + `ingester` 注入缝（CR-M3-01）。
- `src/videosummary/deps.py`：`fix_tools` 新增 `chmod_fn` + POSIX `0o755`（CR-M3-02）；模块 docstring 补「存在即跳过不校验」说明（CR-M3-05）。
- `src/videosummary/doctor.py`：`interpreter_version` + `version_probe` 注入缝；python 项选定解释器双口径（CR-M3-04）。
- `README.md`：「环境自检与自愈」补幂等跳过不校验的说明（CR-M3-05）。
- `tests/test_pipeline_guard.py`：重写吞异常用例 + 新增全新 URL 端到端用例 + `FakeIngester`（CR-M3-01/03）。
- `tests/test_doctor.py`：新增 `test_posix_chmod_executable`、`test_python_selected_interpreter_version_checked`（CR-M3-02/04）。
- 用例数：62 → 65（净增 3：全新 URL、POSIX chmod、python 双口径；`test_same_source…` 为重写非新增）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（5 条全部接受并修改）
- [x] `python -m compileall -q src tests` 通过
- [x] 托管 Python：`PYTHONPATH=src python -m unittest discover -s tests` → **65 用例 OK**（2 个 typer 相关跳过，托管环境无 typer，与既往一致）
- [x] 完整依赖 venv（`~/.cache/video-to-summary/venv`）：同命令 → **65 用例 OK，0 跳过**
- [x] 新增用例均可独立复现修复前缺陷（CR-M3-01 用例修复前 `NameError`；CR-M3-02/04 用例针对新增行为）
- [x] 无 monkeypatch，全部走构造注入缝（`ingester`/`chmod_fn`/`version_probe`）
- [x] M1/M2 已验收行为不变（65 用例含全部历史回归）
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
