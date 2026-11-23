# R2 评审基线

> 日期：2026-11-23（Asia/Shanghai）
> 评审方：DSH 评审 Agent
> 对应提交：`2f0ebbbb1f4f3544bc00f48586ef1695065682b2`（`fix: resolve CR-01..CR-10`）
> 设计基线：`docs/DESIGN.md` v1.1 @ `sha256:b416515c052811f10628f7af5d8c9f71502b30b30734a8c8f952f7e2c1ca71a1`
> 用途：R2 设计/代码复评的冻结基线；下一轮重新计算。

## 1. 环境与执行

| 项 | 值 |
|---|---|
| 工作目录 | `D:\kimi\Workspaces\videoSummary` |
| git HEAD | `2f0ebbbb1f4f3544bc00f48586ef1695065682b2` |
| OS | Windows |
| Python | 3.14.6（`C:\Python314\python.exe`） |
| pytest | 9.0.3 |
| FunASR | 当前解释器未安装（`ModuleNotFoundError`） |
| ffmpeg / ffprobe / yt-dlp | 位于 `C:\Users\awei98\.cache\video-to-summary\bin`；不在 PATH |
| 端到端真实视频 | 本轮未执行；AC-01 仍未提供 |

## 2. 测试结果

### 2.1 完全权限（仅执行测试，不改代码）

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
........................                                                 [100%]
24 passed in 2.05s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 24 tests in 2.004s
OK
```

`python -m compileall -q src tests` 退出码 0。

### 2.2 workspace-write 下的环境限制

同一命令在默认 `workspace-write` 下结果为 `13 passed, 11 failed`，失败全部是
`tempfile.TemporaryDirectory()` 在 Low 完整性令牌下无法创建/清理临时子目录
（`PermissionError`），不是断言失败。该限制不影响对代码逻辑的静态判定，但说明
`docs/DESIGN.md` §6.1 的验收命令需要明确执行权限或改造测试临时目录策略（见 AC-01）。

## 3. 文件哈希（SHA-256，34 个产品文件）

| 文件 | SHA-256 |
|---|---|
| `docs/DESIGN.md` | `b416515c052811f10628f7af5d8c9f71502b30b30734a8c8f952f7e2c1ca71a1` |
| `README.md` | `ce0a295c64e13762783e34563e4a53a39dd8cf9fbb6326bde7ea5b48329fe429` |
| `pyproject.toml` | `8a1f79d6773b25fa44e934effdbbdc3554e00f9c0a73a60a534252ccd6c42d66` |
| `src/videosummary/__init__.py` | `e7683665ec710d9b6d64dcf320dae7bf6acd4cb859a8a9070961a9c7ea5cba84` |
| `src/videosummary/cli.py` | `bd71af2fc8a02f66f0ca8debb4f73586254509d3701579336cf5204c3427750a` |
| `src/videosummary/config.py` | `3d889128cbe49f3f1eae88d45a7638f2cf0985ed1c6fe1f1ebc220b1f0e25c46` |
| `src/videosummary/deps.py` | `8f6901b953a96c72d5df437bc44a468b8978a391eb4a0199570f231038dbea6d` |
| `src/videosummary/models.py` | `7fbf6783f0d2cfce8024e8bb228e6eeacb22a74d07eefd3a1b50819952f9294f` |
| `src/videosummary/pipeline.py` | `53a037cedbabd92788fbf228778277e1bd414dce6bc98f4de3671c6ca6cfee6a` |
| `src/videosummary/transcript.py` | `fdb163da2f5b6888d35b5c6b7bb5fcbbe3318dd069bd4433f85ebf731168ca08` |
| `src/videosummary/asr/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/asr/base.py` | `a96491230bc8be070140bb8ee81ab554639b9899467675555817a811d1e93e4f` |
| `src/videosummary/asr/funasr_local.py` | `8abd02b6462cb2281e8cadfcd09c27fb8f8f7d4d7aabb8213a4232a8100c6493` |
| `src/videosummary/audio/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/audio/base.py` | `315c61eb421e67c9eecd6c95d3d0b779d6b539a3227f220e4368c597c8826093` |
| `src/videosummary/audio/ffmpeg.py` | `f591e583d70319b0c5ea706ab23a8e75a29ff5727a391ccb4fabd41fe4ea4649` |
| `src/videosummary/ingest/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/ingest/base.py` | `e2c222ce72c813d21b3671291c4f8d341516ee8e9a67fb3639be303131a62cd1` |
| `src/videosummary/ingest/local.py` | `287e96a7958761e26ed5c46a99ef308711592bb8b37bfc0a90f6dba6ea45ecdc` |
| `src/videosummary/ingest/ytdlp.py` | `1a0fe683752b429b9f11a246726043cc0aab39b71dce3c86c5f7fd744c77b916` |
| `src/videosummary/segment/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/segment/base.py` | `385cb5f680947526543b41f553f973004be191d42f92cc8aff1e3e4a00393618` |
| `src/videosummary/segment/fixed_overlap.py` | `7daa1687b704a21208d4b0f3f855113231962d202bb65f0bca0cba30f4253a44` |
| `src/videosummary/storage/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/storage/jobs.py` | `78ca41aec21966c3b08bde0675db5be49184b26924a698db7882ecec1383c056` |
| `src/videosummary/summarize/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/summarize/base.py` | `5baf2f10f35af8b73389b6f83b0da81466e03c74ef677bd76257d17ac1e00357` |
| `src/videosummary/summarize/openai_compat.py` | `550ce735d7c774356a34f62a1b28d94c5604935860ea7c85e012af052039b064` |
| `tests/test_asr_fallback.py` | `471a0532f8899d146ce5a36edb5bd9340034c01d8aba91161727f4d397de38c6` |
| `tests/test_config.py` | `ea84f7aa862e764fa30bd3abeac91f7c18c4c124a2f29549791814c065420df3` |
| `tests/test_fixed_overlap.py` | `992530bf5a9cbd7d2bbd10eefbd463f7568c39a03e5e81594be0326b33f18081` |
| `tests/test_jobs.py` | `ba0bd27795b2b45f0e00bdd82071a901dc909df0533059acc56ea0d273e0d96e` |
| `tests/test_pipeline_guard.py` | `e069c8952fc2be760af3f9e05e84d610f6a9d466134867b11530b6c96af67b3b` |
| `tests/test_segment_cache.py` | `3544e1820699f499d75dce6eadfc501a6cb7b36002b03ad2b3fbbb0e6bfc29e1` |

## 4. R2 复现证据

- `docs/review/records/evidence/r2/sidecar_truncated_chunk.py` → `sidecar_matches: True`
- `docs/review/records/evidence/r2/asr_cache_stale.py` → `OLD TRANSCRIPT...`
- `docs/review/records/evidence/r2/invalid_audio_resume.py` → `job stage: failed`，`audio.wav` 仍损坏
- 说明：`docs/review/records/evidence/r2/README.md`

## 5. 说明

- R1 基线（`R1-baseline.md`）仍保留为历史；R2 以本文件为准。
- `docs/DESIGN.md` v1.1 的变更说明见其 §0（`docs/DESIGN.md:7-28`）。
- 本轮评审只写 `docs/review/**`，未修改 `src/**`、`tests/**`、`docs/DESIGN.md`、`pyproject.toml`、`README.md`。
