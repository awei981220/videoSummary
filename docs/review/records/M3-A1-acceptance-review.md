# M3 Gate A R1 验收评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | M3 §6.3B 两场景真实验收证据 |
| 基线 | `M3-A1-baseline.md`；设计 v1.10；代码 `f7feafa`；证据 `e527761` |
| 轮次 | **M3-A1 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED`（Windows 范围；2 条 Advisory） |
| 结论 | **通过**：两场景达成，M3 收口 |

## 1. §6.3A 自动化验收

| 验收点 | 证据 | 判定 |
|---|---|---|
| 检测顺序（env → PATH → cache → old） | `test_order_env_path_cache_old`、`test_env_var_empty_or_invalid_is_unset` | ✅ |
| doctor 报告/退出码/无 api_key | `test_all_ready_exit0_and_no_api_key`、`test_missing_tool_exit2_with_hint` | ✅ |
| funasr 解释器双口径 | `test_funasr_interpreter_semantics`、`test_python_selected_interpreter_version_checked` | ✅ |
| 包数据 prompts | `test_package_prompts_readable_and_match_repo_fallback`；s1 doctor `[OK] prompts` | ✅ |
| 阶段集自检 | `test_summary_only_skips_ffmpeg_and_funasr`、`test_missing_ffmpeg_fail_fast_no_artifacts` | ✅ |
| `--fix` fake 三用例 | `TestFixTools` 成功/校验失败清理/幂等 | ✅ |
| CLI help | `test_help_commands` | ✅ |
| LLM 非阻断 | `test_llm_unconfigured_non_blocking` | ✅ |

命令：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
65 passed in 18.91s
```

## 2. §6.3B 场景①：干净 venv + 保留工具 + 纯 resume

- clean venv `pip install .` 成功，`venv-clean/Scripts/v2s.exe` 存在；
- `v2s doctor` exit 0，7 项 OK；funasr 按选定解释器口径 OK（当前 clean 无、旧 skill venv 有），附重启提示；
- `v2s resume .acceptance/m1/bv1c-out` exit 0；媒体/audio/ASR 复用，`summary_key` 一致复用 `summary.md`；`summary.md` mtime 未变；
- 产物布局与源码运行一致。

判定：**通过**。

## 3. §6.3B 场景②：清工具缓存 + `--fix` + `v2s run`

- 沙箱 HOME 模拟无旧缓存；前置 `doctor` exit 2，ffmpeg/ffprobe/yt-dlp 缺失，符合预期；
- `doctor --fix` 首次遇到代理断连：exit 2、临时文件清理、含手动指引，失败路径符合 §4.5；
- 重试成功：gyan ffmpeg zip + yt-dlp release 真实下载，sha256/size 校验，解压/落盘；内置复检 exit 0，7 项 OK；
- 选定解释器（旧 skill venv 3.13.13）执行 `v2s run fixture.wav`：exit 0；normalize → segment → FunASR → MiniMax 摘要（HTTP 200）→ `transcript.txt`/`transcript.json`/`summary.md`/`run.json` 齐全；
- `job.json stage=done, error=null`；`run.json llm_model=MiniMax-M3.1-Flash`；
- 文本产物 `api_key`/`Authorization`/`Bearer`/`sk-` 0 命中；`s2-home` 无 `.tmp` 残留；yt-dlp hash 与 manifest 一致；
- `summary.md` 六段齐全，空段写“无”，`validate_sections=True`。

判定：**通过**（Windows 范围）。

## 4. Advisory（不阻断 M3 收口）

### AR-M3-01 [Advisory] macOS `S_IXUSR`/真实 `--fix` 未实测

- 依据：`M3-C2-code-review.md` AD-M3-C2-01；Gate A 证据 `s2-fix.txt` 为 Windows；`s2-fix-attempt1` 也 Windows。
- 观察：POSIX chmod 代码路径由 recording fake 覆盖；macOS 真实二进制可执行位未实测。
- 影响：Windows 范围内 M3 验收有效；macOS 发布前仍需实测（D-17 已标“macOS 路径待重测”）。
- 处理：作为 M4/发布前检查项，不阻断 M3 Windows 收口。
- 状态：`OPEN`（Advisory）

### AR-M3-02 [Advisory] 场景②使用 10s 静音 fixture，ASR 0 句、summary 全“无”

- 依据：`s2-run.txt` 末尾 `识别完成，共 0 句`；`s2-run-out/summary.md` 六段正文均为“无”。
- 观察：这证明 CLI/环境/自愈/真实 LLM 调用链路，但不证明“有内容的视频转写+摘要”；M1（真实视频 375 句）与 M2（真实摘要）已覆盖内容路径。
- 影响：M3 的环境/CLI 验收目标不受影响；不建议把该 fixture 当内容质量证据。
- 处理：M4 可用真实短视频做补充；不阻断 M3。
- 状态：`OPEN`（Advisory）

## 5. 结论

- §6.3A 8/8 通过；§6.3B 场景①/②通过；65 测试 + compileall 通过。
- **M3 Gate A R1 通过**（Windows 范围）；M3 设计 v1.10、代码 `f7feafa`、验收证据 `e527761` 收口。
- 2 条 Advisory 留 M4/发布前（macOS 实测、真实短视频补充），不构成 M3 阻断。
- 无需分歧摘要。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Blocker/Major | 下一动作 |
|---|---|---|---|---|---|
| M3-A1 | 2026-11-24 | `e527761` / v1.10 | **通过（Windows）** | 0 | M3 收口，进入 M4 准备 |
