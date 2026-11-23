# M2 Gate C R1 代码评审基线

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`daa1de7`（`feat(m2): OpenAI 兼容 map-reduce 摘要`）
> 设计基线：`docs/DESIGN.md` v1.6 @ `sha256:7b09ff12fcbfeb0839e7197a3bd93153fafdcb14cef968ec4bac9d331aeb8af2`
> 轮次：**M2-C1 / 3**（Gate C 第 1 轮）

## 1. 变更范围

```text
git diff --name-only 7cc09af..daa1de7
README.md, docs/DESIGN.md, prompts/*, src/videosummary/config.py,
src/videosummary/pipeline.py, src/videosummary/summarize/*,
tests/test_summarize.py
```

- 设计 v1.5 → v1.6：只明确 Gate C 条件（DR-M2-11/12）的 fixture 入口与断言映射，无契约语义变化。
- M2 代码/模板/测试首次落地。
- M1 代码保持；M1 38 个测试随全量运行。

## 2. 测试结果

完全权限下：

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
46 passed in 22.13s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 46 tests in 16.606s
OK
```

`compileall` 退出码 0。`workspace-write` 下 tempfile 临时目录仍受限；测试以完全权限执行。

## 3. 关键文件哈希

| 文件 | SHA-256 |
|---|---|
| `docs/DESIGN.md` | `7b09ff12fcbfeb0839e7197a3bd93153fafdcb14cef968ec4bac9d331aeb8af2` |
| `src/videosummary/summarize/openai_compat.py` | `9f55b161e176de4f00b46bc7afc398c87e947cc7c23ed6ea2e5b3d5423f9545c` |
| `src/videosummary/summarize/base.py` | `12de1185bd29fc9a13750a7a0981f79cd5b3d117e727f8a9790aaa7f2f821f75` |
| `src/videosummary/pipeline.py` | `d95d1a2229c206e1ba701a6cf0a7f473a14faec809f4d005d579b9030fdd9653` |
| `src/videosummary/config.py` | `66a89f5e77e7135aa0e7b5a6c017484a7649b86495b7a9b2e766506f52d17737` |
| `prompts/map.md.j2` | `0e7e7a41fb99f517e7baabcd1685945b3f2894a3a5cd7fa08d243c37e37825dd` |
| `prompts/reduce.md.j2` | `9437eff0f75827aeb1218bf7cba490967eddb7f7d89665e4d9cc602719fd07c2` |
| `tests/test_summarize.py` | `7b6870a0cec37939f6ba652d4aeda3d787e1284e90f73387441ce6f34e8ec2da` |

## 4. 环境

| 项 | 值 |
|---|---|
| git HEAD | `daa1de7` |
| OS / Python | Windows / 3.14.6 |
| ffmpeg/ffprobe | `~/.cache/video-to-summary/bin` |
| FunASR | 当前解释器未安装（M2 测试用 mock ASR） |
| 真实 LLM | 未配置；Gate A 使用人工指定配置 |

## 5. 说明

- 本轮只评审 M2 代码/测试；M1 回归以 46 用例全量通过为准。
- Gate C 的 DR-M2-11/12 条件必须在本报告逐条核验。
