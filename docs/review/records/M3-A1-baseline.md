# M3 Gate A R1 验收基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`e527761`（M3 Gate A 证据）；代码 `f7feafa`；设计 v1.10
> 设计基线：`docs/DESIGN.md` v1.10 @ `sha256:b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95`
> 轮次：**M3-A1 / 3**（Gate A 第 1 轮）

## 1. 输入与证据

- 证据目录：`docs/review/records/evidence/m3/gate-a/`
- 场景①：`.acceptance/m3/gate-a/venv-clean/` + `.acceptance/m1/bv1c-out/`
- 场景②：`.acceptance/m3/gate-a/s2-home/`、`fixture.wav`、`s2-run-out/`
- 真实下载：`s2-home/.cache/videosummary/bin/{ffmpeg,ffprobe,yt-dlp}.exe`
- 真实 LLM：MiniMax-M3.1-Flash（M2 已验收配置）

## 2. 测试结果

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
65 passed in 18.91s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 65 tests in 18.411s
OK
```

`compileall` 通过（M3-C2 基线）。

## 3. 关键证据文件

| 文件 | 大小 | 说明 |
|---|---|---|
| `s1-doctor.txt` | 889 | clean venv doctor exit 0，7 项 OK |
| `s1-resume.txt` | 460 | clean venv `v2s resume` exit 0，summary_key 复用 |
| `s2-doctor-before.txt` | 739 | 沙箱 HOME doctor exit 2，三工具缺失 |
| `s2-fix-attempt1.txt` | 1111 | 首次下载中断，清理/手动指引 |
| `s2-fix.txt` | 2126 | `--fix` 成功 + 内置复检 exit 0 |
| `s2-run.txt` | 52224 | 选定解释器 `v2s run` 端到端，exit 0 |

## 4. 产物核对

- `s2-run-out/job.json`：`stage=done`、`error=null`。
- `s2-run-out/run.json`：`llm_model=MiniMax-M3.1-Flash`，平台 Python 3.13.13。
- `s2-run-out/summary.md`：六段标题齐全，空段写“无”；`validate_sections` True。
- `s2-run-out/transcript.txt`/`transcript.json` 存在；ASR 0 句（10s 正弦 fixture）。
- 文本产物扫描 `api_key`/`Authorization`/`Bearer`/`sk-` 均 0 命中。
- `s2-home` 下无 `.tmp` 残留；`yt-dlp.exe` 的 sha256 与 manifest 一致；ffmpeg/ffprobe 为 zip 提取后的二进制。
- `s1` 的 `summary.md` mtime 未变、`summary_key` 未变，clean venv 的 `v2s.exe` 存在。

## 5. 环境

| 项 | 值 |
|---|---|
| OS | Windows 11 |
| 场景① Python | 3.13.13（clean venv） |
| 场景② Python | 3.13.13（旧 skill venv，选定解释器） |
| 真实下载 | gyan.dev ffmpeg zip、yt-dlp GitHub release |
| macOS | 未实测（Advisory） |

## 6. 说明

- 本轮按 §6.3B 两场景验收；macOS `S_IXUSR` 与真实 `--fix` 不在本机范围。
- 场景②使用 10s 正弦本地 fixture，ASR 0 句属预期；M1/M2 已用真实视频覆盖内容路径。
