# R3 评审基线

> 日期：2026-11-23（Asia/Shanghai）
> 评审方：DSH 评审 Agent
> 对应提交：`c3597743b626ee7371af242f0407e74dd84287c9`（`fix: resolve CR-11..CR-14`）
> 设计基线：`docs/DESIGN.md` v1.2 @ `sha256:f1a7ecc93db230ec897e4c67bd22261cad317dc085e3a1e2a54bf306bacd940d`
> 用途：R3 终评的冻结基线；本轮为第 3/3 轮。

## 1. 环境与执行

| 项 | 值 |
|---|---|
| 工作目录 | `D:\kimi\Workspaces\videoSummary` |
| git HEAD | `c3597743b626ee7371af242f0407e74dd84287c9` |
| OS | Windows |
| Python | 3.14.6 |
| pytest | 9.0.3 |
| FunASR | 当前解释器未安装 |
| ffmpeg / ffprobe / yt-dlp | 位于 `C:\Users\awei98\.cache\video-to-summary\bin` |
| 真实视频端到端 | 未执行（AC-01 仍未提供） |

## 2. 测试结果

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
....................................                                     [100%]
36 passed in 2.14s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 36 tests in 2.246s
OK
```

`python -m compileall -q src tests` 退出码 0。

> 环境备注：`workspace-write` 的 Low 令牌下 `tempfile.TemporaryDirectory()` 仍不可用，测试会出现 11 个 `PermissionError`；完全权限下 36 个用例全部通过。该限制不影响 R3 代码判定，但 AC-01 的验收命令需要固定执行权限（或改造测试临时目录策略）。

## 3. 文件哈希（SHA-256，38 个文件）

| 文件 | SHA-256 |
|---|---|
| `docs/DESIGN.md` | `f1a7ecc93db230ec897e4c67bd22261cad317dc085e3a1e2a54bf306bacd940d` |
| `README.md` | `ce0a295c64e13762783e34563e4a53a39dd8cf9fbb6326bde7ea5b48329fe429` |
| `pyproject.toml` | `8a1f79d6773b25fa44e934effdbbdc3554e00f9c0a73a60a534252ccd6c42d66` |
| `AGENTS.md` | `faf3ebd4015ecd3eb0c54f02d5f52fb6f1ca4ef127e4a1e1eb2780d2834e2db5` |
| `src/videosummary/__init__.py` | `e7683665ec710d9b6d64dcf320dae7bf6acd4cb859a8a9070961a9c7ea5cba84` |
| `src/videosummary/cli.py` | `bd71af2fc8a02f66f0ca8debb4f73586254509d3701579336cf5204c3427750a` |
| `src/videosummary/config.py` | `3d889128cbe49f3f1eae88d45a7638f2cf0985ed1c6fe1f1ebc220b1f0e25c46` |
| `src/videosummary/deps.py` | `8f6901b953a96c72d5df437bc44a468b8978a391eb4a0199570f231038dbea6d` |
| `src/videosummary/models.py` | `7f63308cfd910295eb9183dfa4a0ddbc4473a7ab9998b2566036191800729fcc` |
| `src/videosummary/pipeline.py` | `4510c8d8c50a21b9ee9ab6024a7e0e9a0ada933ac4a7901d847d512a0975ec8e` |
| `src/videosummary/transcript.py` | `fdb163da2f5b6888d35b5c6b7bb5fcbbe3318dd069bd4433f85ebf731168ca08` |
| `src/videosummary/asr/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/asr/base.py` | `a96491230bc8be070140bb8ee81ab554639b9899467675555817a811d1e93e4f` |
| `src/videosummary/asr/funasr_local.py` | `8f2753476a95601f412da8e58ed20a8a00076f705179be1733f603282f24dd4e` |
| `src/videosummary/audio/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/audio/base.py` | `315c61eb421e67c9eecd6c95d3d0b779d6b539a3227f220e4368c597c8826093` |
| `src/videosummary/audio/ffmpeg.py` | `d6f305d926ab9c370c6f29c420cabc18adbe94b2479f1e113ecaeac00ad1f027` |
| `src/videosummary/ingest/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/ingest/base.py` | `e2c222ce72c813d21b3671291c4f8d341516ee8e9a67fb3639be303131a62cd1` |
| `src/videosummary/ingest/local.py` | `287e96a7958761e26ed5c46a99ef308711592bb8b37bfc0a90f6dba6ea45ecdc` |
| `src/videosummary/ingest/ytdlp.py` | `1a0fe683752b429b9f11a246726043cc0aab39b71dce3c86c5f7fd744c77b916` |
| `src/videosummary/segment/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/segment/base.py` | `385cb5f680947526543b41f553f973004be191d42f92cc8aff1e3e4a00393618` |
| `src/videosummary/segment/fixed_overlap.py` | `11325225ec7a04eb77c48bc68641bbd3e6bfb9114e113a1c3aa96e78495a82d5` |
| `src/videosummary/storage/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/storage/jobs.py` | `78ca41aec21966c3b08bde0675db5be49184b26924a698db7882ecec1383c056` |
| `src/videosummary/summarize/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/videosummary/summarize/base.py` | `5baf2f10f35af8b73389b6f83b0da81466e03c74ef677bd76257d17ac1e00357` |
| `src/videosummary/summarize/openai_compat.py` | `550ce735d7c774356a34f62a1b28d94c5604935860ea7c85e012af052039b064` |
| `tests/fake_backends.py` | `cce541ad70630ec691ae6fb027313253f6234523d51cb6fb4c16d4e8c94f72e2` |
| `tests/test_asr_cache.py` | `0a8aaab8137416c651c02afdc733bc3c91d011d4935d8aafd62af217677e531f` |
| `tests/test_asr_fallback.py` | `471a0532f8899d146ce5a36edb5bd9340034c01d8aba91161727f4d397de38c6` |
| `tests/test_config.py` | `ea84f7aa862e764fa30bd3abeac91f7c18c4c124a2f29549791814c065420df3` |
| `tests/test_fixed_overlap.py` | `992530bf5a9cbd7d2bbd10eefbd463f7568c39a03e5e81594be0326b33f18081` |
| `tests/test_jobs.py` | `ba0bd27795b2b45f0e00bdd82071a901dc909df0533059acc56ea0d273e0d96e` |
| `tests/test_pipeline_guard.py` | `bb6f3785ff69c216eafe3dbc2b1512778d0dee6f9fe64887c1c2dfce2c89612e` |
| `tests/test_pipeline_resume.py` | `5e501f43f112312d43fa19520bf8dd32cb0749e4fe9b15cee845227e3ab8927c` |
| `tests/test_segment_cache.py` | `63af5624fc9d7c314b1ccad071e7cd42478448402b5abbdc72dce8e251ba4fbb` |

## 4. 说明

- R1/R2 基线保留为历史；R3 以本文件为准。
- 本轮评审只写 `docs/review/**`，未修改产品文件；产品文件哈希与本表一致。
- AC-01 仍未提供：`docs/DESIGN.md` §6.1A 的 1205s fixture + mock ASR 端到端用例、§6.1B 的真实视频证据均未见。
