# M2-C1 Gate C 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M2-C1-code-review.md`（M2 Gate C R1，结论：通过（带 5 个 Minor 条件））
> 基线：代码 `daa1de7` / 设计 v1.6 `7b09ff12…` → 本轮修补后设计 v1.7

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置 | 验证 |
|---|---|---|---|---|
| CR-M2-01 | 接受并修改 | `openai_compat.py:34` `PROMPTS_DIR = …parents[3] / "prompts"`，pip 安装后失效 | `openai_compat.py` `_default_prompts_dir()`：`VIDEOSUMMARY_PROMPTS_DIR` 环境变量 → 仓库根 `prompts/`；README 配置节补说明；package data 打包按评审建议留 M3 | `test_template_rendering` 等 10 条摘要用例全过（模板解析路径生效） |
| CR-M2-02 | 接受并修改 | `openai_compat.py:215-219` 注释“在飞片作废”与 `shutdown(wait=False)` 实际行为不符 | `openai_compat.py` 改为 `shutdown(wait=True, cancel_futures=True)`：排队片取消、在飞片执行完并正常落盘（partial 有效可复用）；DESIGN.md v1.7 §4.3 并发模型措辞同步 | 新增 `test_parallel_failure_inflight_persist`（`map_workers=4` 失败路径：在飞片 partial 落盘且 resume 复用、失败片重算、排队片至多 1 个重算） |
| CR-M2-03 | 接受并修改 | `validate_sections` 只查标题不查空段正文，违反 §4.3 空值规则的完整落地 | `openai_compat.py` `validate_sections` 改为行锚定正则提取六段标题 + 逐段正文非空校验（空段必须写“无”） | 新增 `test_empty_section_rejected`：空段 reduce → 校验失败、`stage=failed`、summary.md 不落盘；`test_six_sections` 保留“无”段正向断言 |
| CR-M2-04 | 接受并修改 | `pipeline.py` `llm_model = cfg.llm.model`，注入 summarizer 时与实际模型不一致 | `pipeline.py` ⑦：model 改取 `summarizer.signature().get("model")`，回退全局配置 | `test_six_sections` 新增断言：注入 `model="m1"` 的 summarizer 时 `run.json.llm_model == "m1"`，且全文无 api_key |
| CR-M2-05 | 接受并修改 | `README.md:12` “当前进度：M1”过期 | README 改为“M2 已实现并通过代码评审；M3 待启动” | 目检 |

## 2. 不接受项的理由

无。五个 Minor 全部接受。

## 3. 修改摘要（本轮）

- **代码**：`summarize/openai_compat.py`（PROMPTS_DIR 可配置、validate_sections 空段校验、失败路径 `wait=True`）；`pipeline.py`（`llm_model` 取签名）。
- **设计**：DESIGN.md v1.7，仅 §4.3 并发模型措辞澄清（在飞片执行完并落盘，“作废”限进程终止场景）；文头留档 v1.6 基线 `sha256:7b09ff12fcbfeb0839e7197a3bd93153fafdcb14cef968ec4bac9d331aeb8af2`。
- **测试**：`tests/test_summarize.py` 新增 2 用例（并行失败在飞片落盘复用、空段拒绝），`test_six_sections` 补 `run.json` 断言；总计 **48 用例 × 连续 3 轮全 OK**。
- **文档**：README 进度描述更新、补 `VIDEOSUMMARY_PROMPTS_DIR` 说明。
- **留 M3 的事项**：`prompts/` 纳入 package data（CR-M2-01 的打包侧，评审报告明确“M3 打包时处理”，不阻断 M2）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（5 条全部接受并修改）
- [x] 修改后有可复现命令与输出：`PYTHONPATH=src python -m unittest discover -s tests` → `Ran 48 tests ... OK`（连续 3 轮）
- [x] 编译/静态检查通过：`python -m compileall -q src tests` 无输出
- [x] 新增用例直接覆盖 CR-M2-02/03/04 的行为断言
- [x] 非目标未被引入；M1/M2 既有契约不变
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
