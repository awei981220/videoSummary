# M1 自动化验收记录（AC-01 / §6.1A fixture + mock ASR）

> 提交方：编码方 ｜ 日期：2026-11-23 ｜ 对应验收单：`docs/DESIGN.md` v1.2 §6.1A
> 用例位置：`tests/test_e2e_fixture.py`（可重复执行，无需人工干预）

## 1. 输入

- **合成 fixture**：测试运行时由 ffmpeg 生成 1205s、16kHz 单声道 WAV（440Hz 背景正弦音，595–607s 叠加 880Hz 标记音），不落库、可复现。
- **ASR**：可控 mock。`MockASR` 用于边界合并与重切用例；`InterruptMockASR` 用于中断用例——逐块写 asr 缓存、`fail_at` 指定的块起抛 `RuntimeError("simulated interruption")` 模拟进程终止，`transcribed` 记录实际转写的块序号。块 0 返回 597.5s 起的跨界句“记录边界句完整版”（终点 605.0，跨 600s 边界）；块 1 返回其重叠带残缺版（全局起点 597.5，应被信任区过滤）+ 611.0s 正常句；块 2 返回末尾句。
- **归一化/切片/合并/逐字稿**：全部真实实现（`FfmpegAudioBackend`、`FixedOverlapSegmenter`、`write_transcript`）。

## 2. 命令

```text
PYTHONPATH=src python -m unittest discover -s tests -p test_e2e_fixture.py -v   # 从仓库根执行
```

## 3. 期望 → 实际 → 判定

| 验收点 | 期望 | 实际 | 判定 |
|---|---|---|---|
| 600s 边界无缺口 | 跨界句完整保留、全局时间正确 | `记录边界句完整版` start=597.5 / end=605.0；`第二块正常句` start=611.0 | ✅ |
| 无重复 | 残缺版被信任区丢弃、每句唯一 | `记录边界句残缺版` 不在合并结果；`len(texts)==len(set(texts))` | ✅ |
| 中断 → failed（AR-01） | 转写中途异常 → `stage=failed`、error 记录中断原因、无 transcript | `fail_at=1` 首跑抛 `RuntimeError`；job `stage=failed`、`error` 含 `simulated interruption`；`transcribed==[0]`、`asr/chunk_0000.json` 存在、`chunk_0001.json` 不存在、无 transcript | ✅ |
| 中断续跑（AR-01） | resume 上游零重做、只补未完成块、最终 done | resume 后 `transcribed==[1,2]`（块 0 缓存命中）；`audio.wav` 与全部 chunk 的 size+mtime 快照前后一致；`stage=done`、error 清空；边界句仍完整保留 | ✅ |
| 续跑不重切 | 二次运行 chunk mtime 完全不变 | `_chunk_mtimes` 前后一致；`stage=done` | ✅ |
| 参数变化全部重切（AR-02） | `chunk_seconds=300` 后新 plan 每个块均重切 | 块数 3→5（新块与旧块同名者覆盖重写）；旧名 3 块 mtime 全部变化；新 plan 5 个块齐全；5 个 sidecar 的 `segmenter.chunk_seconds` 全部为 300（逐块断言，非仅首块） | ✅ |
| 端到端完成 | 各次运行最终均 `done` | job.json 均为 `done`、无残留 error | ✅ |

## 4. 运行输出（2026-11-23，本机完全权限）

```text
test_boundary_resume_and_reparam (test_e2e_fixture.TestM1FixtureE2E.test_boundary_resume_and_reparam) ... ok
test_interrupt_and_resume (test_e2e_fixture.TestM1FixtureE2E.test_interrupt_and_resume) ... ok
Ran 2 tests in 3.123s — OK

全量：PYTHONPATH=src python -m unittest discover -s tests
Ran 38 tests in 9.574s — OK
```

## 5. 备注

- 无 `sentence_info` 的回退块场景由 `tests/test_asr_fallback.py` 覆盖（CR-04），本 fixture 聚焦边界合并与中断/续跑/重切。
- 与 §6.1A 原文的一处偏差说明：标记音的存在对 mock ASR 无影响（句段由 mock 精确给出），保留标记音只为与未来真实 ASR 复跑兼容。
- 参数变化后旧 plan 的同名块（`chunk_0000`–`chunk_0002`）被新切块直接覆盖重写，mtime 全部更新；多余旧块（若有）按设计留作孤儿，不影响新 plan 的签名校验。

## 修订说明

- **2026-11-23（R2 整改）**：按 Gate A R1 评审意见更新——① 新增 AR-01 中断-续跑自动化用例（`test_interrupt_and_resume`）及对应验收点两行；② AR-02：参数变化用例由“仅断言首块重切”强化为逐块断言（5 个新块 sidecar 签名全为 300、旧名块 mtime 全变），同步上表；③ AR-03：§2 命令由 `python -m unittest test_e2e_fixture -v` 修正为 `python -m unittest discover -s tests -p test_e2e_fixture.py -v`（旧写法从仓库根执行会因缺少 `tests` 包路径而 ImportError）；④ 修正原“旧块保留为孤儿（共 8 块）”的错误描述——实测同名块被覆盖重切，共 5 块。运行输出刷新为 38 用例全量结果。
