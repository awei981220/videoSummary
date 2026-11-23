# R1 评审基线

> 日期：2026-11-23（Asia/Shanghai）
> 评审方：DSH 评审 Agent
> 用途：R1 设计与代码评审的冻结基线。下一轮必须重新计算哈希；任一文件变化即视为新基线。

## 1. 环境

| 项 | 值 |
|---|---|
| 工作目录 | `D:\kimi\Workspaces\videoSummary` |
| OS | Windows（`platform.platform()` 由运行环境提供） |
| Python | 3.14.6（`C:\Python314\python.exe`）；另装 3.13 |
| pytest | 9.0.3 |
| FunASR | 当前解释器未安装（`import funasr` → `ModuleNotFoundError`） |
| ffmpeg / ffprobe / yt-dlp | 位于 `C:\Users\awei98\.cache\video-to-summary\bin`；不在 PATH；`~/.cache/videosummary/bin` 不存在 |
| 端到端运行 | 本轮未执行（缺少 FunASR 与可直接调用的媒体样本） |

## 2. 测试执行

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
......                                                                   [100%]
6 passed in 0.02s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests -v
Ran 6 tests in 0.001s
OK
```

测试仅覆盖 `tests/test_fixed_overlap.py` 的分块计划与合并纯逻辑。

## 3. 文件哈希（SHA-256）

| 文件 | SHA-256 |
|---|---|
| `docs/DESIGN.md` | `2dbf827498d3370269b671f8babc51c1360da15eeb6c70401bbd326ef8a67e2d` |
| `pyproject.toml` | `ca3717fbe6df14559e6cb538ee73d74ceb7af5e53b572dae480358bf3820f8e6` |
| `README.md` | `c84b5cd0e12eabe26bbf01460ca364d62c1cd5617f5587cea18ccfdb962761f0` |
| `src/videosummary/__init__.py` | `e7683665ec710d9b6d64dcf320dae7bf6acd4cb859a8a9070961a9c7ea5cba84` |
| `src/videosummary/cli.py` | `d0411e6c7e7fac5ab921114a19d69d46fc5571495b95e46284a190de79f38694` |
| `src/videosummary/config.py` | `6a91ef400935526242d92cbec7775e25a784b0f81a77eee73229693458721278` |
| `src/videosummary/deps.py` | `8f6901b953a96c72d5df437bc44a468b8978a391eb4a0199570f231038dbea6d` |
| `src/videosummary/models.py` | `7fbf6783f0d2cfce8024e8bb228e6eeacb22a74d07eefd3a1b50819952f9294f` |
| `src/videosummary/pipeline.py` | `d36ec355d2ffefd6bad8ccb76488cd56e32471e3a11220591cf9e9de274354c0` |
| `src/videosummary/transcript.py` | `fdb163da2f5b6888d35b5c6b7bb5fcbbe3318dd069bd4433f85ebf731168ca08` |
| `src/videosummary/asr/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/asr/base.py` | `8107df1e30073d6c0d50a00de8c92bf86f74860233bda863ee0b70e25c50f7d1` |
| `src/videosummary/asr/funasr_local.py` | `a93cf03ff32f3fd3f4140a71314fefdf0ff254d0ea2c090af69c2190476af3d2` |
| `src/videosummary/audio/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/audio/ffmpeg.py` | `8c5f90935c53c68be9c81282a4260622381c409e0b35dcd2425f2e15d7b695a6` |
| `src/videosummary/ingest/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/ingest/base.py` | `e2c222ce72c813d21b3671291c4f8d341516ee8e9a67fb3639be303131a62cd1` |
| `src/videosummary/ingest/local.py` | `287e96a7958761e26ed5c46a99ef308711592bb8b37bfc0a90f6dba6ea45ecdc` |
| `src/videosummary/ingest/ytdlp.py` | `ed6b81916fe9c5444df843326c03cd8600b5709e7746cb2b508600062dbc2a28` |
| `src/videosummary/segment/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/segment/base.py` | `5c0506463241e06bca3dcd8d165812e3480e8b39154de5130ca324b006c12c10` |
| `src/videosummary/segment/fixed_overlap.py` | `32163f4f2e685bcc7d56fb40482485a520bf676c7459c9a2a8698599c3d7cfd0` |
| `src/videosummary/storage/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/storage/jobs.py` | `adc8b882fe7c6899075dc3c216d20b2245c630770d720286bcd424b8a8983ab3` |
| `src/videosummary/summarize/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/summarize/base.py` | `5baf2f10f35af8b73389b6f83b0da81466e03c74ef677bd76257d17ac1e00357` |
| `src/videosummary/summarize/openai_compat.py` | `550ce735d7c774356a34f62a1b28d94c5604935860ea7c85e012af052039b064` |
| `tests/test_fixed_overlap.py` | `992530bf5a9cbd7d2bbd10eefbd463f7568c39a03e5e81594be0326b33f18081` |

## 4. 版本库说明

工作区存在 `.git` 目录，但当前受限会话无法读取（`git status` 报 “not a git repository”）。因此本轮基线**以文件哈希为准**；若编码方在完全权限下能读取 git，请在下一轮基线中补充 `git rev-parse HEAD` 与工作区状态。

## 5. 环境备注（影响修复执行，不影响本轮判定）

当前 `workspace-write` 会话对工作区**根目录**与新建目录可写，但对既有 `src/`、`tests/` 子目录及其中文件写入被拒（完整性标记未覆盖旧子树；沙箱以 Low 完整性运行）。这意味着：

- 评审方写 `docs/review/**` 不受影响；
- **编码方在本会话策略下无法直接修改源码**，需要切换到完全权限（或重启会话让 DSH 重新授权）后再执行修复；
- 该问题属于评审环境/DSH 授权问题，不作为代码缺陷计入 CR 编号。

## 6. 基线变更规则

- 下一轮评审前重新计算上述哈希；任何变化都记录在 `R<n>-baseline.md`。
- 评审报告引用的行号以本基线为准；文件改动后旧行号可能失效，复审必须重新定位。

## 7. 修订说明（2026-11-23，权限补齐后）

按用户授权，已完成工作区写入权限补齐，**不改变 §3 的任何产品文件哈希**：

- `src/videosummary`、`tests` 子树已补当前用户完全控制与 Low 完整性标记；`docs/review/**` 保持可写。
- 在 `workspace-write` 下验证：向 `src/videosummary/`、`tests/`、`docs/review/` 写探针成功；`python -m pytest -q -p no:cacheprovider` 结果为 `6 passed`；`python -m compileall -q src tests` 退出码 0。建议测试固定带 `-p no:cacheprovider`：DSH 根目录的“禁止删除子项”策略会让 pytest 缓存临时目录残留为不可读目录，影响下次收集。
- `.git` 现可读：HEAD 为 `efa6d40520b7d2110671442a0e0e87254922e848`；`git status` 未见产品文件的 modified 条目（`docs/review/` 为未跟踪目录）。§4 的“无法读取”描述的是修复前状态，以本节为准。
- §5 的“编码方无法直接修改源码”描述的是修复前状态；现在编码方可在 `workspace-write` 内修改 `src/**`、`tests/**`。评审与工作区内沙盒测试不再为这些操作请求完全权限。
- 仍会请求审批的只剩“真正越界”的操作：写工作区外目录、改 ACL/完整性标记、安装系统级依赖等；这些不属于评审文档写入或工作区内测试。

## 8. 目录迁移说明（2026-11-23）

用户新建 `docs/` 并把 `docs/DESIGN.md` 移入其中（commit `6aa0536`：`docs/DESIGN.md => docs/DESIGN.md`），本轮将评审目录由 `docs/review/` 移至 `docs/review/`。仅做路径迁移，不改变 R1 的结论、Finding 编号或证据内容：

- 所有评审文档中的 `docs/review/...` 引用已改为 `docs/review/...`；`docs/DESIGN.md` 引用已改为 `docs/DESIGN.md`。
- `docs/DESIGN.md` 的 SHA-256 仍为 `2dbf8274…`，与 §3 一致。
- `README.md` 在 `6aa0536` 中因链接改为 `docs/DESIGN.md` 而变化，当前哈希为 `298788984b52a3e6a5ffb785966502ba63cf52d6fa6450ef9e5f9b3018da778e`；§3 中的 `c84b5cd0…` 是**迁移前**的 R1 基线，不代表当前内容。
- 证据脚本已改为从所在位置向上查找 `pyproject.toml` 与 `src/` 定位工作区根；移动到 `docs/review/` 后，三个复现脚本均已重新运行通过。
- 目录移动与路径同步已记录在 commit `3a16568`（`Relocate review/ into docs/review/, sync path references`）；当前 HEAD 以 `git rev-parse HEAD` 为准。流程 v1.1 的 R-16 上库门禁以 `docs/review/REVIEW_PROCESS.md` 为准。
