# R2 验收评审报告（Gate A）

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | AC-01 整改：`tests/test_e2e_fixture.py` @ `a98ddaf`、响应 `4019759` |
| 基线 | `R2-acceptance-baseline.md`；代码基线 `1699bc3`；设计 v1.2 |
| 轮次 | Gate A R2 / 3 |
| 日期 | 2026-11-23 |
| 评审方 | DSH 评审 Agent |
| 状态 | `APPROVED` |
| 结论 | **通过**：AR-01/02/03 全部关闭；A 自动化、B 真实视频均满足 §6.1；M1 验收通过 |

## 1. 复核范围与方法

- 复核 R1 验收的 AR-01（中断自动化）、AR-02（全部重切断言）、AR-03（证据文档）。
- 独立运行 38 个用例、2 个 fixture 用例，并核对产品代码无变化。
- 真实视频 B 沿用 R1 已通过证据；本轮确认 `.acceptance` 关键产物哈希未变。

## 2. AR-01–AR-03 复核

| Finding | 状态 | 复核依据 | 说明 |
|---|---|---|---|
| AR-01 自动化缺中断 | `CLOSED` | `test_e2e_fixture.py:66-99`（`InterruptMockASR`）、`173-206`（`test_interrupt_and_resume`） | 首跑 `fail_at=1`：抛 `RuntimeError`、`stage=failed`、error 含 `simulated interruption`、`transcribed==[0]`、`chunk_0000.json` 存在/`chunk_0001.json` 不存在、无 transcript；resume 后 `transcribed==[1,2]`、audio/chunks size+mtime 快照不变、`stage=done`、error 清空、边界句仍完整。 |
| AR-02 只断言首块重切 | `CLOSED` | `test_e2e_fixture.py:159-171` | 参数变化后 5 块齐全；旧名 3 块 mtime 全部变化；5 个 sidecar 的 `segmenter.chunk_seconds` 全部为 300。 |
| AR-03 文档命令/过期说明 | `CLOSED` | `AC-01-automated-fixture.md:15`；`AC-01-real-video.md:62` | 修正为 `unittest discover -s tests -p test_e2e_fixture.py -v`，实测 2 tests OK；真实视频记录以追加修订说明保留历史原文，注明 fixture 已补齐。 |

> 说明：`InterruptMockASR` 是测试替身，自身按文件存在性做缓存；真实 `FunAsrLocalBackend`
> 的签名/块哈希缓存路径由 `tests/test_asr_cache.py` 与真实视频 B 的 `asr/chunk_0000/0001.json`
> 覆盖。两者合起来覆盖“测试可控中断”和“真实缓存复用”两条路径。

## 3. 验收点

### 3.1 §6.1A 自动化

| 验收点 | 实际 | 判定 |
|---|---|---|
| fixture | ffmpeg 生成 1205s、595–607s 标记音 | ✅ |
| 边界/去重 | 597.5–605.0 跨界句保留、残缺版丢弃、无重复 | ✅ |
| 中断 → 续跑 | `test_interrupt_and_resume`：只补块 1/2，上游不变 | ✅ |
| 续跑不重切 | 二次运行 chunk mtime 不变 | ✅ |
| 参数变化全部重切 | 5 块齐全、旧名块 mtime 全变、sidecar 全为 300 | ✅ |
| 命令可复现 | `pytest -q -p no:cacheprovider` 38 passed；fixture 2 tests OK | ✅ |

### 3.2 §6.1B 真实视频

沿用 R1 已通过证据，关键值复核未变：

- `BV1cAyYzxEaT`、810.453s、标题匹配；
- 375 句（原始 381、过滤 6）；
- 590–610s 13 句，`[599.74–600.65]` 跨 600s 完整，最大句间空隙 0.6s；
- `source.mp4`/`audio.wav`/chunks 的 size+mtime 续跑前后一致；
- `asr/chunk_0000.json` mtime 未变、只重转块 1；
- 无 `summary.md`（M1 跳过摘要）。

## 4. 测试与回归

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
38 passed in 6.56s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests
Ran 38 tests in 5.407s
OK
```

- `compileall` 退出码 0。
- `git diff --name-only 1699bc3..HEAD -- src docs/DESIGN.md pyproject.toml README.md` 为空：产品代码/设计/依赖未变，本轮只改测试与证据文档。
- 未发现非目标越界或新增依赖。

## 5. 结论与下一动作

- 阻断项统计：Blocker 0，Major 0，Minor 0，Advisory 0。
- 结论：**Gate A R2 通过**，M1 验收完成。
- Gate D/C 已在 R3 通过；三门下全部通过，M1 可以进入交付/推送阶段。
- 下一动作：按 `R-16` 提交 `PUSH-REQUEST`，由人工确认 **commit 范围 / 分支 / 远端** 后执行推送；评审通过本身不构成推送授权。
- 本轮无分歧，不需要《分歧摘要》。

## 6. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| Gate A R1 | 2026-11-23 | `1699bc3` | 不通过 | 1（AR-01） | 补中断用例 |
| Gate A R2 | 2026-11-23 | `a98ddaf` / `4019759` | **通过** | 0 | R-16 推送确认 |
