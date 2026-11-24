# M3 Gate C R2 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `f7feafa`：M3-C1 的 5 条修复 |
| 基线 | `M3-C2-baseline.md`；设计 v1.10 `b0b1aa3f…` |
| 轮次 | **M3-C2 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（带 1 条 Gate A 实测条件） |
| 结论 | **通过**：CR-M3-01 Blocker 与 CR-M3-02 Major 已修复；65 个测试通过 |

## 1. R1 发现复核

| Finding | 状态 | 复核依据（`f7feafa`） | 说明 |
|---|---|---|---|
| CR-M3-01 [Blocker] `source_dir` 未定义 | `CLOSED` | `pipeline.py:294-296` | DOWNLOADING 分支先 `source_dir = output / "source"`，再 `fetcher.fetch`；新增 `ingester` 注入缝；`test_fresh_url_run_downloads_into_source_dir` 走全新 URL 到 done 并断言 `source/` 路径。 |
| CR-M3-02 [Major] POSIX 无可执行位 | `CLOSED` | `deps.py:246-248` | 非 windows 平台在 `os.replace` 前 `chmod_fn(staged, 0o755)`；默认 `os.chmod`；新增 `test_posix_chmod_executable` 断言 0o755 与无 `.exe` 后缀。 |
| CR-M3-03 [Minor] 吞异常用例 | `CLOSED` | `tests/test_pipeline_guard.py:37-63` | 删除 `except Exception: pass`；相同 source 走 FakeIngester + Fake 后端成功路径，断言 `txt.exists()` 与 params。 |
| CR-M3-04 [Minor] Python 只查当前进程 | `CLOSED` | `doctor.py:111-126`、`:216-246` | 新增 `interpreter_version` 子进程探测；python 项双口径（当前 + 选定解释器）；新增 3.9/3.11 用例。 |
| CR-M3-05 [Minor] 已存在目标不校验 | `CLOSED`（文档化） | `deps.py:9-11`、`README.md` 环境节 | 明确“幂等跳过只查存在，不校验可用性/版本；坏文件手动删除”；接受该路线。 |

## 2. 测试与回归

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
65 passed in 18.91s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 65 tests in 18.411s
OK
```

- `compileall` 通过。
- M1/M2 的 48 个历史用例包含在 65 个中并通过。
- 新增用例直接覆盖 URL 主路径、成功路径、POSIX chmod、Python 双口径。

## 3. 剩余 Gate A 实测条件（不阻断 C2）

**AD-M3-C2-01**：`chmod 0o755` 在 Windows 测试宿主以 recording `chmod_fn` 验证；真实 POSIX `S_IXUSR` 需在 macOS 宿主（或 Gate A 的 mac 场景）用真实 `--fix` 后 `stat` 核对。代码路径本身正确，属验证环境限制，不阻断 Gate C。

**AD-M3-C2-02**：M3 B 场景②的真实下载/`v2s run` 尚未执行；由 Gate A 负责（Windows 真实 `--fix` + 选定解释器 `v2s run`，mac 若可用则补 `S_IXUSR`）。

## 4. 通过项

- 全新 URL 不再 `NameError`；`source_dir` 在 `fetch` 前定义，`ingester` 注入缝与 M1/M2 后端注入一致。
- POSIX 工具落盘前补可执行位；Windows `.exe` 分支不变。
- 测试不再吞异常；成功路径与 URL 路径均有回归。
- doctor 的 Python 双口径与 funasr 选定解释器口径一致；LLM 可选/非阻断保持。
- `--fix` 幂等/存在即跳过的边界已文档化；无新增 CLI 面。
- 65 测试 + compileall 通过；无新增 Blocker/Major。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 0；Advisory 2（POSIX 实测、M3 B 真实验收留 Gate A）。
- 结论：**M3 Gate C R2 通过**。M3 代码可进入 Gate A；不输出分歧摘要。
- 下一动作：
  1. 执行 M3 Gate A 场景①（干净 venv + 保留工具 + 纯 resume）；
  2. 场景②（Windows 清缓存 → `doctor --fix` 真实下载 → 选定解释器 `v2s run` 端到端）；
  3. 若 mac 可用，补真实 `--fix` 后 `S_IXUSR` 核对；
  4. 证据归档 `docs/review/records/evidence/m3/`。
- 若 Gate A 发现真实制品/下载/入口问题，退回编码方修，不重开 M3 设计门。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| M3-C1 | 2026-11-24 | `d52addb` | 不通过 | Blocker 1/Major 1 | 修复 |
| M3-C2 | 2026-11-24 | `f7feafa` | **通过** | 0 | M3 Gate A |
