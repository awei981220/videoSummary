# M5-P2 复审响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M5-P2-design-review.md`（结论 **APPROVED**，2 Minor + 1 Advisory，M5 收口）
> 修复提交：见本节末 git log ｜ 日期：2026-12-07

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| M5-P2-01 [Minor] connect/write/pool 是 `min(t,30)` 非设计「固定 30s」 | 接受并修改（改代码对齐设计） | 评审原句「改为固定 `30.0`（read 仍 t），或把设计改为 `min(t,30)`；补构造断言」 | `src/videosummary/summarize/openai_compat.py`：抽出 `_httpx_timeout(read_timeout)`，`connect=write=pool=30.0` 固定（read 仍传 t）；`_HttpxTransport.__call__` 换用该函数 | 新增 `test_httpx_timeout_semantics`：t=1 → 三相位 == 30.0（不随 base 收缩）、t=240 → read=240 且 connect=30.0（不随 attempt 放大）；全量 103 passed |
| M5-P2-02 [Minor] A2 文档行数 80 实为 69 | 接受并修改 | 评审原句「更正为 69 行」 | `docs/review/records/evidence/m5/M5-A2-evidence.md` §2：更正为「**69 行** / 8 个 run_id（A1 50 + A2 19）/ 18 个 LLM 事件」，标注（P2-02 更正） | 与评审方核验的 `a2-final-events.log` 一致 |
| M5-P2-03 [Advisory] 空内容无 v1.18 真实样本 | 接受为已知限制 | 评审原句「接受为已知限制……不阻断 M5」 | 无代码动作；`M5-A2-evidence.md` 已有如实记录 | 后续真实复现时事件自然留痕 |

## 2. 验证清单

- [x] 所有 Finding 已逐条响应（2 Minor 闭环 + 1 Advisory 接受）
- [x] 单元测试通过：**103 passed**（M1–M4 79 + M5 24）
- [x] 编译检查通过：`compileall -q src tests`
- [x] 非目标未被引入：仅超时构造方式变化（行为等价于设计文本），重试/事件/脱敏口径不变
