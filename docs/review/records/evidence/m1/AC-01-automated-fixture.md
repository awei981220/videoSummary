# M1 自动化验收记录（AC-01 / §6.1A fixture + mock ASR）

> 提交方：编码方 ｜ 日期：2026-11-23 ｜ 对应验收单：`docs/DESIGN.md` v1.2 §6.1A
> 用例位置：`tests/test_e2e_fixture.py`（可重复执行，无需人工干预）

## 1. 输入

- **合成 fixture**：测试运行时由 ffmpeg 生成 1205s、16kHz 单声道 WAV（440Hz 背景正弦音，595–607s 叠加 880Hz 标记音），不落库、可复现。
- **ASR**：可控 mock（`MockASR`）。块 0 返回 597.5s 起的跨界句“记录边界句完整版”（终点 605.0，跨 600s 边界）；块 1 返回其重叠带残缺版（全局起点 597.5，应被信任区过滤）+ 611.0s 正常句；块 2 返回末尾句。
- **归一化/切片/合并/逐字稿**：全部真实实现（`FfmpegAudioBackend`、`FixedOverlapSegmenter`、`write_transcript`）。

## 2. 命令

```text
PYTHONPATH=src python -m unittest test_e2e_fixture -v   # 或 discover 全量
```

## 3. 期望 → 实际 → 判定

| 验收点 | 期望 | 实际 | 判定 |
|---|---|---|---|
| 600s 边界无缺口 | 跨界句完整保留、全局时间正确 | `记录边界句完整版` start=597.5 / end=605.0；`第二块正常句` start=611.0 | ✅ |
| 无重复 | 残缺版被信任区丢弃、每句唯一 | `记录边界句残缺版` 不在合并结果；`len(texts)==len(set(texts))` | ✅ |
| 续跑不重切 | 二次运行 chunk mtime 完全不变 | `_chunk_mtimes` 前后一致；`stage=done` | ✅ |
| 参数变化重切 | `chunk_seconds=300` 触发全部重切 | 块数 3→5（旧块保留为孤儿）；`chunk_0000.wav` mtime 变化；sidecar 签名更新为 300 | ✅ |
| 端到端完成 | 三次运行均 `done` | job.json 均为 `done`、无 error | ✅ |

## 4. 运行输出（2026-11-23，本机完全权限）

```text
test_boundary_resume_and_reparam (test_e2e_fixture.TestM1FixtureE2E.test_boundary_resume_and_reparam) ... ok
Ran 1 test in 1.654s — OK

全量：PYTHONPATH=src python -m unittest discover -s tests
Ran 37 tests in 3.988s — OK
```

## 5. 备注

- 无 `sentence_info` 的回退块场景由 `tests/test_asr_fallback.py` 覆盖（CR-04），本 fixture 聚焦边界合并与续跑/重切。
- 与 §6.1A 原文的一处偏差说明：标记音的存在对 mock ASR 无影响（句段由 mock 精确给出），保留标记音只为与未来真实 ASR 复跑兼容。
