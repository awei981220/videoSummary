# R1 Gate A 验收基线（AC-01 证据）

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`1699bc3a210894d31402ffd237fc73424dbd3d14`（AC-01 fixture；真实视频证据在 `d113d1e`）
> 设计基线：`docs/DESIGN.md` v1.2 @ `sha256:f1a7ecc9…`
> 说明：这是 Gate A 的**第 1 轮**验收基线，不是 Gate D/C 的第 4 轮。

## 1. 环境

| 项 | 值 |
|---|---|
| 当前评审 Python | 3.14.6 |
| 真实视频运行 Python | 3.13.13（`~/.cache/video-to-summary/venv`，见 `AC-01-real-video.md`） |
| FunASR / torch | 1.4.28 / 2.15.0+cpu（真实视频） |
| ffmpeg / ffprobe / yt-dlp | `~/.cache/video-to-summary/bin` |
| 自动化测试 | 完全权限下 37 个用例通过；`workspace-write` 下 `tempfile` 临时目录受限 |

## 2. 证据哈希

| 文件 | SHA-256 |
|---|---|
| `tests/test_e2e_fixture.py` | `fec822bc7ab6e5f8d581f1b63050f39a2459269d25516af23ca818a48d649325` |
| `docs/review/records/evidence/m1/AC-01-automated-fixture.md` | `20fabc7121cb7f322240d050f8e5ff8e7fadc02d3b93f26f013b2bfef8ed98aa` |
| `docs/review/records/evidence/m1/AC-01-real-video.md` | `364ed8303b084fded27e3975664f37efe225b0e9529685291a0d83b47520de97` |
| `docs/review/records/evidence/m1/job.json` | `64a6d50e0085996d98c7b825891ea9fb2a0c45e890f3b18a77f56364128e5cc1` |
| `docs/review/records/evidence/m1/run.json` | `c7a6530e9181ec7590e2286497ab9ea3113e3dc5428913fa0e23de1e6dfe147b` |
| `docs/review/records/evidence/m1/transcript-585-615s.txt` | `3d18f1637adebf15a9923b23b60b7b784797bd2f7783b2807377bfca2556e4da` |
| `docs/review/records/evidence/m1/pre-resume-mtimes.txt` | `28526c8b6e92f124d89c44137886f738b3549c1e7f34039976fb275ceed1b37a` |

## 3. 真实视频实际产物（`.acceptance/m1/bv1c-out/`，本地未入库）

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `job.json` | 392 | `64a6d50e…`（与证据副本一致） |
| `run.json` | 751 | `c7a6530e…`（与证据副本一致） |
| `transcript.json` | 61504 | `23af7cf09080a6a460f57c194acf4aa04b0ed783bcc04021e77c6aad2c2898ee` |
| `transcript.txt` | 20387 | `fcc7f5c8afb53f385651d40a69e622cd6a4b330ca5ddc360f4b0e8e73dc9c8b8` |
| `source/source.info.json` | 25113 | `93fa0e45c15541b2e6fa45f32a58310e6efeb47130a7e31f7017134ce4d01c22` |
| `audio.wav` | 25934584 | `d123292d1c6200a0953071e06a1cb6ad5a958fd5b8b6ab4ab3ebe639d04a6392` |
| `chunks/chunk_0000.wav` | 19360078 | `3418b23c863e9fbec23357be582d7ee932ca028bd73fc5d335597b32cfb44bfa` |
| `chunks/chunk_0001.wav` | 6894574 | `c59ec25089a3d2a5bb49673760d80e3d23e3b592c999df5eacb5672fe99d408f` |

- `source.info.json`：`id=BV1cAyYzxEaT`，`duration=810.453`，`upload_date=20261121`，标题《英伟达股价腰斩…》。
- 分块 sidecar：`audio_duration=810.453313`、`audio_hash` 与 `audio.wav` 一致、`chunk_duration` 分别为 605.0 / 215.453，与窗口吻合。
- ASR 缓存：两个块的 `chunk_hash` 均与块内容一致，`cache_signature.segmenter` 为 `fixed_overlap/600/5`。

## 4. 测试命令与结果

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
37 passed in 4.00s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 37 tests in 3.735s
OK
```

注意：`docs/review/records/evidence/m1/AC-01-automated-fixture.md` 中写的
`python -m unittest test_e2e_fixture -v` 从仓库根目录执行会 ImportError；应使用
`python -m pytest -q -p no:cacheprovider` 或 `python -m unittest discover -s tests -p test_e2e_fixture.py -v`。
这是证据文档的 Minor 问题，不影响 `pytest` 的实际通过。

## 5. 说明

- `.acceptance/` 已被 `.gitignore` 忽略；大媒体文件不入库，`job.json`/`run.json` 文本副本与本地实际产物哈希一致。
- 本基线只覆盖 AC-01 证据；Gate D/C 仍以 `R3-baseline.md` 为准。
