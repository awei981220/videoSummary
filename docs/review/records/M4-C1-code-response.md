# M4-C1 Gate C 响应（被评审方提交）

> 提交方：编码方
> 对应评审报告：`M4-C1-code-review.md`（M4-C1，结论：CHANGES_REQUIRED，1 Major + 2 Minor）
> 评审基线：`dd1f6d3`；本轮修复基于评审提交 `856b792` 之上
> 结论：**3 条 Finding 全部接受，无异议项**

## 1. 逐条响应

| Finding | 结论 | 修改位置 | 验证 |
|---|---|---|---|
| CR-M4-01 [Major] resume 路由只看 `summary.md` 存在性，存在但失效（六段/summary_key 不符）被误判 no-op | 接受并修改 | `web/app.py`：新增 `summary_valid_for_resume(d, cfg)`——复用 M2 `OpenAICompatSummarizer.summary_valid` 判定（存在 + 六段完整 + summary_key 一致），从 `transcript.json` 重建 segments；transcript.json 缺失/损坏等无法校验的情形一律视为失效（交由 pipeline 重建裁决）。resume 路由 done 分支改为 `not summarize or summary_valid_for_resume(d, cfg)` → no-op，否则走 LLM 检查 → 入队 | 新增 `tests/test_web.py::test_resume_done_invalid_summary_requeues`：done + 垃圾 summary.md（`"not a valid summary"`）+ 有效 transcript.json → POST resume 返回 200 且 `status == "queued"`（非 no-op）→ fake pipeline 覆写 summary.md → 断言内容被替换。同时把 `test_restart_recovery_and_resume_semantics` 的 no-op 夹具升级为真正有效的摘要（transcript.json + 六段 summary.md + 与配置签名一致的 summary_key.json，新增 `_write_valid_summary` 帮手），修复前该夹具的伪摘要会导致 no-op 断言假通过 |
| CR-M4-02 [Minor] 静态页只在 failed 显示重试按钮，done 缺摘要无入口 | 接受并修改 | `web/static/index.html` `showState()`：done 时拉取 `GET /api/jobs/{id}` 详情，若 `detail.artifacts.summary` 为假则显示按钮并改文案「补摘要」（与 POST resume 的补摘要语义一致） | `test_static_page` 新增断言 `"artifacts.summary" in html`（入口逻辑标记）；交互行为属 Gate A §6.4B 人工验收范围 |
| CR-M4-03 [Minor] POST /api/jobs 无参数类型/范围校验 | 接受并修改 | `web/app.py`：新增 pydantic `JobCreateIn` 请求体模型——`chunk_seconds: int \| None = Field(gt=0)`、`overlap_seconds: Field(ge=0)`、`summarize: StrictBool \| None`（拒绝 `"false"` 等字符串）、`hotwords: list[str] \| None`（拒绝裸字符串）；路由签名改为 `body: JobCreateIn`，非法 → FastAPI 422 | 新增 `tests/test_web.py::test_create_job_param_validation`：`chunk_seconds="abc"`/`chunk_seconds=-5`/`overlap_seconds=-1`/`summarize="false"`/`hotwords="关键词"` 均 422；合法参数 201 且 `chunk_seconds=600` 等随任务持久化（§4.1.1） |

**关于 422 状态码的说明**：评审请求动作为「非法参数 → 4xx 拒绝」。FastAPI 请求体校验失败的标准响应码即 422（Unprocessable Content，RFC 9110，属 4xx），由框架统一产出，符合「4xx 拒绝」语义，故未自造 400。

## 2. 不接受项的理由

无。三条 Finding 全部接受。

## 3. 修改摘要（本轮，`856b792` 工作区改动）

- `src/videosummary/web/app.py`：`summary_valid_for_resume` + resume 路由 done 分支改有效性判定（CR-M4-01）；`JobCreateIn` 请求体模型（CR-M4-03）；`recover_interrupted` docstring 格式修整（顺手项，无行为变化）。
- `src/videosummary/web/static/index.html`：done 缺摘要时显示「补摘要」按钮（CR-M4-02）。
- `tests/test_web.py`：新增 `test_create_job_param_validation`、`test_resume_done_invalid_summary_requeues`；`test_restart_recovery_and_resume_semantics` 夹具升级为有效摘要；`test_static_page` 补 CR-M4-02 断言；新增 `_write_valid_summary` 帮手与 `_TEST_CFG` 统一测试配置。
- 用例数：77 → 79（净增 2）。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（3 条全部接受并修改）
- [x] `python -m compileall -q src tests` 通过
- [x] 完整依赖 venv（`~/.cache/video-to-summary/venv`）：`PYTHONPATH=src python -m unittest discover -s tests` → **79 用例 OK，0 跳过**
- [x] 托管 Python：同命令 → **79 用例 OK（skipped=16：14 web + 2 typer，托管环境缺 fastapi/typer，与既往一致）**
- [x] Web 用例连跑 8 轮全 OK（Windows 并发稳定性）
- [x] 新增用例均可独立复现修复前缺陷（CR-M4-01 用例修复前返回 no-op；CR-M4-03 用例修复前非法参数被静默接受/落盘）
- [x] 无 monkeypatch，全部走构造注入缝（`runner`/`pipeline_fn`/`config`/`id_fn`）
- [x] M1/M2/M3 已验收行为不变（79 用例含全部历史回归）
- [x] 未删除/改写历史评审记录
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
