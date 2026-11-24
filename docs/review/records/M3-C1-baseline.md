# M3 Gate C R1 代码评审基线

> 日期：2026-11-24 ｜ 评审方：DSH 评审 Agent
> 对应提交：`d52addb`（`feat(m3): v2s doctor/--fix + 阶段集启动自检 + prompts 包数据`）
> 设计基线：`docs/DESIGN.md` v1.10 @ `sha256:b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95`
> 轮次：**M3-C1 / 3**（Gate C 第 1 轮）

## 1. 变更范围

```text
git diff --name-only ee9b86e..d52addb
README.md, pyproject.toml, src/videosummary/{cli,deps,doctor,pipeline}.py,
src/videosummary/{prompts,tools_manifest.toml},
src/videosummary/summarize/openai_compat.py,
tests/{test_doctor,test_pipeline_guard}.py,
docs/review/records/evidence/m3/manifest-verification.md
```

- `doctor` / `--fix` / 阶段集自检 / prompts 包数据 / tools_manifest 首次落地。
- M1/M2 代码回归保持。
- M3 Gate A 尚未执行。

## 2. 测试结果

完全权限下：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
62 passed in 18.69s
```

`compileall` 退出码 0。测试通过**未覆盖**全新 URL 任务的 `run` 路径（见 CR-M3-01）。

## 3. 关键文件哈希

| 文件 | SHA-256 |
|---|---|
| `docs/DESIGN.md` | `b0b1aa3f3176fb0a6716c1892a9d299539eaf0ad22c72053c1a03a346e42ef95` |
| `src/videosummary/pipeline.py` | `0b3bf7b30449c6f1301a3a1b9964515dec68e139df03c451b74cf6e20d85a6c8` |
| `src/videosummary/deps.py` | `a592581f0d17611eec0b09fd6571c9b7d922512a24e36a074bc380044a40b2dd` |
| `src/videosummary/doctor.py` | `880adf47f5b26937869a9abe3b2e3eefe335790bb415c23150547bf2e38ae86c` |
| `src/videosummary/cli.py` | `eb5db92f2193c3574242902b1ee617bb1a48e8b75003c33b0977a38c64c9edf9` |
| `src/videosummary/tools_manifest.toml` | `3314241cd6b7187f2cd2ce7f40ffea3ab1bc718ff5dbd3a0aa39028e0276ecaf` |
| `tests/test_doctor.py` | `0c4619eeb31d355f30347ad02f6866ef9e813990e3a43605237e3dd19f81e0b7` |
| `tests/test_pipeline_guard.py` | `7d7c6243d1d411efbb5362c871adfabb769b247b782e4c3c0415324b01bc08ce` |

## 4. 环境

| 项 | 值 |
|---|---|
| git HEAD | `d52addb` |
| OS / Python | Windows / 3.14.6 |
| ffmpeg/ffprobe | 便携缓存可用；`v2s` 不在 PATH |
| 真实下载证据 | `docs/review/records/evidence/m3/manifest-verification.md`；原始文件 `.acceptance/m3/dl/`（约 218MB） |

## 5. 说明

- 本轮只审 M3 Gate C；Gate A 的干净 venv/真实下载端到端尚未执行。
- 评审只写 `docs/review/**`，不修改代码。
