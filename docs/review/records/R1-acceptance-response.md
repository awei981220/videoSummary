# R1 Gate A 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`R1-acceptance-review.md`（Gate A R1，结论：不通过，1 Major + 2 Minor）
> 基线：R1 代码基线 `1699bc3` → 本轮整改提交 `a98ddaf`；设计 v1.2 不变（无需改动）

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| AR-01 | 接受并修改 | `docs/DESIGN.md:213`“含端到端用例：首跑 → 中断 → 续跑 → 参数变化重跑” | `tests/test_e2e_fixture.py:66-99`（`InterruptMockASR`）、`tests/test_e2e_fixture.py:173-206`（`test_interrupt_and_resume`） | `PYTHONPATH=src python -m unittest discover -s tests -p test_e2e_fixture.py -v` → `Ran 2 tests ... OK` |
| AR-02 | 接受并修改 | `docs/DESIGN.md:214`“`chunk_seconds` 变化触发全部重切” | `tests/test_e2e_fixture.py:159-171`；证据同步 `evidence/m1/AC-01-automated-fixture.md` §3 | 同上；重切段断言 5 个新块 sidecar `segmenter.chunk_seconds` 全为 300、旧名 3 块 mtime 全变 |
| AR-03 | 接受并修改 | `evidence/m1/AC-01-automated-fixture.md:15`（旧命令）；`AC-01-real-video.md:60`（过期说明） | `AC-01-automated-fixture.md` §2 命令修正；`AC-01-real-video.md` 追加“修订说明” | 修正后命令已从仓库根实测可运行（见 §4） |

## 2. 不接受项的理由

无。三条 Finding 全部接受，无异议项。

## 3. 修改摘要（本轮）

- **设计文档**：无改动（v1.2 维持，sha256 与 R1 基线一致）。
- **代码**：`src/**` 无改动——AR-01/02 均为测试覆盖与断言强度问题，实现行为经新用例验证符合设计。
- **测试**（`tests/test_e2e_fixture.py`，提交 `a98ddaf`）：
  - 新增 `InterruptMockASR`：逐块写 `asr/chunk_XXXX.json` 缓存；`fail_at` 指定的块起抛 `RuntimeError("simulated interruption")`；缓存命中的块直接返回；`transcribed` 记录实际转写块序号。
  - 新增 `test_interrupt_and_resume`（AR-01）：`fail_at=1` 首跑 → 断言 `RuntimeError` 上抛、`job.stage=failed`、`error` 含 `simulated interruption`、`transcribed==[0]`、`asr/chunk_0000.json` 存在而 `chunk_0001.json` 不存在、无 transcript；记录上游 `audio.wav`+全部 chunk 的 (size, mtime) 快照后 resume → 断言 `transcribed==[1,2]`（只补未完成块）、上游快照逐项不变、`stage=done`、`error` 清空、边界句“记录边界句完整版”仍在合并结果中。
  - 强化 `test_boundary_resume_and_reparam` 参数变化段（AR-02）：由“块数 ≥5 + 首块 mtime + 首块签名”改为逐块断言——新 plan 5 块齐全、5 个 sidecar 的 `segmenter.chunk_seconds` 全为 300、旧名 3 块 mtime 全部变化。
  - 修正一处断言期望：参数变化后同名旧块（`chunk_0000`–`chunk_0002`）被新切块**覆盖重切**而非保留为孤儿，块数为 5 而非 8（编码方自查发现并改正，证据文档同步）。
- **证据文档**：
  - `evidence/m1/AC-01-automated-fixture.md`：验收表新增中断两行、重切行改为逐块断言描述；§2 命令修正为 `python -m unittest discover -s tests -p test_e2e_fixture.py -v`（AR-03，旧写法从仓库根执行 ImportError）；§4 运行输出刷新为 2 用例 + 全量 38 用例；末尾追加修订说明。
  - `evidence/m1/AC-01-real-video.md`：第 60 行原文保留（append-only），文末追加修订说明注明“§6.1A fixture 已于同日补齐”（AR-03）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（AR-01/02/03 全部接受并修改）
- [x] 修改后有可复现命令与输出：`PYTHONPATH=src python -m unittest discover -s tests -p test_e2e_fixture.py -v` → `Ran 2 tests in 3.123s — OK`（2026-11-23，本机完全权限）
- [x] 单元测试通过：`PYTHONPATH=src python -m unittest discover -s tests` → `Ran 38 tests in 9.574s — OK`（本机无 pytest，用例为 unittest 编写、兼容 pytest 收集）
- [x] 编译/静态检查通过：`python -m compileall -q src tests` 无输出
- [x] 相关端到端证据已落盘：`evidence/m1/AC-01-automated-fixture.md` §4 刷新；真实视频 B 部分证据本轮不变（R1 已判通过）
- [x] 非目标未被引入：无 `src/**` 改动、无设计变更、无新依赖
- [x] 未删除/改写历史评审记录：`R1-acceptance-review.md` 等历史报告未动，更正均以追加“修订说明”方式
- [x] 已知悉：评审通过不等于推送授权，推送前需按 `R-16` 取得人工确认（PUSH-REQUEST 模板：`docs/review/templates/push-request.md`）
