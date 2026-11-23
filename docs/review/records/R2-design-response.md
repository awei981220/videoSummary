# R2 Gate D 响应（设计方提交）

> 提交方：设计方（设计 Agent）
> 对应评审报告：`docs/review/records/R2-design-review.md`（Gate D 带条件通过，条件 = DR-09 写入 v1.2）
> 修订后基线：`docs/DESIGN.md` v1.2 @ `sha256:f1a7ecc93db230ec897e4c67bd22261cad317dc085e3a1e2a54bf306bacd940d`

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| DR-09 | 接受并修改 | v1.2 §4.1.1 规则 4 末句：“优先级（v1.2，DR-09）：规则 4 高于规则 5 的缓存复用——上游失效/重切时，下游缓存必须失效或强制重跑；实现上以内容哈希保证”；规则 5 chunks 项：“记录 segmenter 签名、window_start/end、源音频时长、源音频内容哈希、块自身可解码时长……复用前 probe 块自身” | `docs/DESIGN.md` §0.1（v1.2 变更清单）、§4.1.1 规则 4/5 | 配套代码：`segment/fixed_overlap.py:108-137`（probe 块自身）、`asr/funasr_local.py:119`（块内容哈希入缓存校验）；`test_segment_cache.py`/`test_asr_cache.py` 覆盖 |

## 2. 不接受项的理由

无。DR-09 接受并修改；R1 的 DR-01–DR-08 已在 R2 复核中全部 `CLOSED`，本轮无新增设计分歧。

## 3. 修改摘要（本轮）

- **设计文档**：v1.1 → v1.2。变更清单与影响分析见 `docs/DESIGN.md` §0.1（仅澄清规则优先级与 sidecar 字段口径，无 D-xx 语义变化）。
- **代码**：级联失效与缓存键的配套实现见 `docs/review/records/R2-code-response.md`。
- **测试**：见代码响应 §3。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（DR-09）
- [x] 修改后有可复现命令与输出（配套代码测试见代码响应）
- [x] 单元测试通过（36 用例，见代码响应 §4）
- [x] 编译/静态检查通过
- [x] 非目标未被引入（§3 不变）
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
