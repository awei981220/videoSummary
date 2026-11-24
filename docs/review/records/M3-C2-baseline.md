# M3 Gate C R2 代码评审基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`f7feafa`（M3-C1 修复）
> 设计基线：`docs/DESIGN.md` v1.10 @ `sha256:b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95`
> 轮次：**M3-C2 / 3**（Gate C 第 2 轮）

## 1. 变更范围

```text
git diff --name-only 768af9c..f7feafa
README.md
src/videosummary/{deps,doctor,pipeline}.py
tests/test_doctor.py
tests/test_pipeline_guard.py
docs/review/records/M3-C1-code-response.md
```

- 修复 CR-M3-01（`source_dir`）、CR-M3-02（POSIX chmod）、CR-M3-03（吞异常用例）、CR-M3-04（Python 双口径）、CR-M3-05（文档化幂等跳过）。
- M3 设计 v1.10 未变；M1/M2 代码未改。

## 2. 测试结果

完全权限下：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
65 passed in 18.91s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 65 tests in 18.411s
OK
```

`compileall` 退出码 0。新增用例覆盖：

- 全新 URL → `DOWNLOADING` → done，`source/` 路径；
- 相同 source 成功路径（不再吞异常）；
- `platform=macos-amd64` 的 `chmod 0o755` 调用；
- 选定解释器 Python 3.9/3.11 双口径。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `f7feafa` |
| OS / Python | Windows / 3.14.6 |
| ffmpeg/ffprobe | 便携缓存可用 |
| 真实 `--fix` | 仍为 M3 Gate A 场景②（Windows 真实下载） |

## 4. 说明

- 本轮只复核 C1 的 5 条及修复回归；不扩展新范围。
- POSIX `S_IXUSR` 的真实宿主机断言留 M3 Gate A（macOS）核验；Windows 测试以 recording `chmod_fn` 代替。
