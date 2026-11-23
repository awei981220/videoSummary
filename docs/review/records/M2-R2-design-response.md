# M2-R2 Gate D 响应（被评审方提交）

> 提交方：设计方
> 对应评审报告：`M2-R2-design-review.md`（M2-R2，结论：不通过，1 Major + 3 Minor；R1 六项全部 CLOSED）
> 基线：v1.4 `sha256:9b60f2e0fc7188acea72b469b44db96e6051757478082752bb25ceeb8a88bab0` → 本轮修订为 v1.5

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置 | 验证 |
|---|---|---|---|---|
| DR-M2-07 | 接受并修改 | v1.4 §6.2A 输入仅“M1 fixture 产物”（4 短句、只切 1 片）与第 5 条“最大在飞片数 ≥2”矛盾，属实——`tests/test_e2e_fixture.py:36-53` 总文本几十字符 | v1.5 §6.2A 新增“M2 fixture”定义（120 句 × 约 110 字符 ≈ 12000+ 字符 → ≥4 片），并发断言移入；M1 fixture 保留给边界/续跑/开关断言 | 见 §3 摘要 1；验收 A 第 5 条在 ≥4 片输入下可执行 |
| DR-M2-08 | 接受并修改 | v1.4 §4.3 `signature()` 字段“backend / model / 切片参数 / map 与 reduce 模板哈希 / max_tokens”漏 `language`，与 §4.1.1 规则 5 的 `summary_key` 不一致，属实 | v1.5 §4.3 `signature()` 补 `language` | 见 §3 摘要 2 |
| DR-M2-09 | 接受并修改 | v1.4 §6.2A 第 4 条“reduce 模板变化 → 相关 partial 与 summary.md 全部重算”与 partial 键（不含 reduce 模板）矛盾，属实 | v1.5 §6.2A 第 4 条拆三项：map 模板/model/language/max_tokens → partial + summary 重算；reduce 模板 → 仅 summary 重算（partial 复用）；base_url → 均复用 | 见 §3 摘要 3 |
| DR-M2-10 | 接受并修改 | v1.4 未定义“已有 summary 的任务 + `--no-summary` 重跑”的旧产物处置，属实 | v1.5 §4.1.1 规则 3 补“旧摘要产物保留并明确提示”（与孤儿块“不删除”同一纪律）；§6.2A 第 7 条拆分全新/已有两种情形 | 见 §3 摘要 4 |

## 2. 不接受项的理由

无。四条 Finding 全部接受。R2 对 DR-M2-06 的“部分接受”结论（§5 为源码树口径）已确认 CLOSED，无需再议。

## 3. 修改摘要（本轮，DESIGN.md v1.4 → v1.5）

1. **M2 fixture（DR-M2-07）**：§6.2A 输入拆为两类——M1 fixture（单片，用于开关/未配置/续跑断言）与 M2 fixture（程序生成 120 句 × 约 110 字符的合成 `transcript.json`，≥4 片，直接落盘不走 ASR，用于并发/缓存/失效键断言）；mock 记录在飞片数；并发断言（第 5 条）在 M2 fixture 下执行，另补 `map_workers=1` 串行对照。
2. **签名口径（DR-M2-08）**：`signature()` 字段补 `language`，与 `summary_key` 一致。
3. **失效断言拆项（DR-M2-09）**：第 4 条按“partial 键字段 / 仅 reduce 字段 / 非失效键”三层拆开，每项给出 partial 与 summary 两侧的明确期望（含 mtime 方向）。
4. **旧摘要处置（DR-M2-10）**：`run --no-summary` 重跑已有摘要任务 → 保留旧 `summary.md`/`summary/` 并提示“已关闭摘要，旧摘要仍保留在任务目录”；验收第 7 条拆分全新任务（无 summary.md）与已有摘要任务（保留 + 提示）两种情形。
5. **变更说明**：§0 新增 0.1（v1.4→v1.5 清单），历史小节顺移为 0.2–0.6；文头留档 v1.4 基线哈希。

- 设计文档：v1.4 → v1.5，变更章节 §0/§4.1.1/§4.3/§6.2。
- 代码：无改动（本轮纯设计修订）。
- 测试：无改动（M2 fixture 与 8 条断言将在编码阶段实现）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（4 条全部接受并修改）
- [x] 修改后可核对：v1.5 各改动点章节锚点见上表；评审方可 diff v1.4 基线 `9b60f2…` 复核
- [x] 单元测试通过：本轮无代码改动，`PYTHONPATH=src python -m unittest discover -s tests` 维持 38 用例 OK
- [x] 编译/静态检查：不适用（纯文档）
- [x] M2 fixture 片数可核算：120 × 110 = 13200 字符 ÷ 3000 字符/片 → 5 片（句边界断开，≥4 片成立），“最大在飞 ≥2 ≤4”可执行
- [x] 非目标未被引入；M1 已验收行为不变
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
