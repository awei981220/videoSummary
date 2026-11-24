# M4-C2 条件项响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M4-C2-code-review.md`（M4-C2，结论：APPROVED，附 1 个 Minor Gate A 条件）
> 评审基线：`7fa67a8`；本轮修复基于复评提交 `80c44d6` 之上
> 结论：**CR-M4-04 接受并修复，无异议**

## 1. 逐条响应

| Finding | 结论 | 修改位置 | 验证 |
|---|---|---|---|
| CR-M4-04 [Minor] 静态页对 `done + summary.md 存在但失效` 仍不显示「补摘要」 | 接受并修改（采评审方案一） | `web/app.py` `job_detail`：artifacts 新增 `summary_valid`（复用 `summary_valid_for_resume`，存在 + 六段 + summary_key 一致）；`static/index.html` `showState()`：补摘要入口判断由 `!artifacts.summary`（存在性）改为 `artifacts.summary_valid === false`（有效性） | `test_resume_done_invalid_summary_requeues` 补断言：失效摘要任务 `artifacts.summary == True` 且 `artifacts.summary_valid == False`；`test_restart_recovery_and_resume_semantics` 补断言：有效摘要任务 `summary_valid == True`；`test_static_page` 标记断言更新为 `artifacts.summary_valid`；`test_end_to_end_done_and_artifacts` artifacts 断言同步（fake 摘要不过六段校验，`summary_valid` 如实为 False） |

**一处超出字面请求的补充（说明而非异议）**：UI 入口增加 `params.summarize === false` 守卫——`summarize=false` 的 done 任务 resume 语义为 no-op（DR-M4-03），若无此守卫按钮可见但点击无效果。属同一入口的正确性收尾，未扩大 API 面。

## 2. 修改摘要（本轮，`80c44d6` 工作区改动）

- `src/videosummary/web/app.py`：`job_detail` artifacts 增加 `summary_valid` 字段。
- `src/videosummary/web/static/index.html`：补摘要入口改用 `summary_valid` + `summarize=false` 守卫。
- `tests/test_web.py`：3 处断言补充/更新（见上表）。用例数不变（79）。

## 3. 验证清单

- [x] `python -m compileall -q src tests` 通过
- [x] 完整依赖 venv：`PYTHONPATH=src python -m unittest discover -s tests` → **79 OK，0 跳过**
- [x] Web 用例连跑 8 轮全 OK
- [x] 无 monkeypatch；未改动已推送的 M4 Gate C 行为契约（artifacts 仅新增字段，向后兼容）
- [x] 浏览器侧交互验证留待 Gate A §6.4B（评审指定）
