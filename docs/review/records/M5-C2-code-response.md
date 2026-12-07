# M5-C2 Gate C 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M5-C2-code-review.md`（结论 **APPROVED**，2 个 Minor 条件）
> 基线：`02ef1f7`；本轮修复提交：见本节末 git log
> 日期：2026-12-07

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| CR-M5-05 | 接受并修改 | `docs/DESIGN.md:386` enum 原文 `timeout / http_429 / http_5xx / transport / http_4xx` 不含 `invalid_response` | `docs/DESIGN.md` 升级 v1.16：§4.3 enum 增补 `invalid_response`（HTTP 200 但响应体非法/缺字段）；§0.1 新增 v1.15→v1.16 变更清单；头部版本与 v1.15 基线行（`sha256:ed0e5f…`，与 M5-C2 基线记录一致） | `git diff` 见下；文档类变更无需测试 |
| CR-M5-06 | 接受并修改 | `tests/test_events.py:290-304` 的 slow_writer 只统计 inflight，不写/解析 events.log | `tests/test_events.py:332-345` 新增 `test_concurrent_map_events_log_integrity`：`map_workers=4` + **默认 writer**（真实 events.log），断言①事件数 == 原始行数（每行可解析、无交错截断）②`seq == 1..N` 与行序一致③5 条 map + 1 条 reduce | 见 §2 验证输出 |

## 2. 验证输出（2026-12-07，本机 `.venv`）

```text
$ PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_events.py -q -p no:cacheprovider
18 passed in 12.11s

$ PYTHONPATH=src .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
97 passed, 1 warning in 31.24s

$ PYTHONPYCACHEPREFIX= .venv/Scripts/python.exe -m compileall -q src tests
OK（无输出）
```

## 3. 验证清单

- [x] 所有 Finding 已逐条响应（CR-M5-05/06 接受并修改）
- [x] 修改后有可复现命令与输出
- [x] 单元测试通过：97 passed（M1–M4 的 79 用例 + M5 的 18 用例）
- [x] 编译检查通过
- [x] 非目标未被引入：DESIGN 仅补枚举值；测试仅新增用例，无生产代码变更
- [x] 设计/代码一致性：`invalid_response` 现已同时存在于契约（DESIGN v1.16 §4.3）与实现（`openai_compat.py:408`）

## 4. 状态

M5 Gate C 的两个 Minor 条件均已闭环，申请随本轮提交一并推送（已经人工确认，推送记录见 `PUSH-20261207-main-3.md`）。M5 Gate A（真实 LLM 验收：resume 事件核对 → timeout=1 制造失败 → 恢复补片）待安排。
