# M4 Gate C R1 代码合规评审报告

## 0. 元信息

| 项 | 值 |
|---|---|
| 评审对象 | `dd1f6d3`：M4 FastAPI REST + SSE + JobRunner + 静态页 |
| 基线 | `M4-C1-baseline.md`；设计 v1.12 `832e456e…` |
| 轮次 | **M4-C1 / 3** |
| 日期 | 2026-11-24 |
| 评审方 | DSH 评审 Agent |
| 状态 | `CHANGES_REQUIRED` |
| 结论 | **不通过**：1 Major（失效 summary 被当成完整）+ 2 Minor |

## 1. 阻断项

### CR-M4-01 [Major] `done + summary.md 存在但内容失效` 的 resume 被误判为 no-op

- **依据**：`src/videosummary/web/app.py:189-193` 原句 `if not summarize or summary_md.is_file(): return {"status": "no-op", ...}`；设计 v1.12 `docs/DESIGN.md:366` 原句“`done + params.summarize=true + summary.md 缺失/**失效**` → 重新入队仅跑 summarize”。
- **观察**：代码只判断 `summary.md` 是否存在，未校验六段标题/顺序/`summary_key`。`summary.md` 损坏、半写、空文件、旧 key 都会被当作“产物齐全”直接 200 no-op，用户无法通过 Web resume 修复。
- **复现**：

  ```text
  预置 done 任务，summary.md = "not a valid summary"
  POST /api/jobs/20991231-000000-abcd/resume
  → 200 {"status":"no-op","detail":"任务已完成，产物齐全"}
  ```

  现有 `test_resume_done_missing_summary` 只覆盖“文件不存在”，没有“文件存在但失效”。
- **影响**：M2 的摘要完整性/缓存失效契约在 Web 面失效；损坏 summary 永远无法补；M4 A-5 的“失效”分支未被验证。
- **请求动作**：用 `OpenAICompatSummarizer.summary_valid()`（或等价六段+summary_key 校验）区分“存在且有效”与“存在但失效”；失效时入队 summarize；补“无效 summary → queued → 修复”用例。
- **状态**：`OPEN`

## 2. Minor

### CR-M4-02 [Minor] 静态页对 `done + 缺 summary` 不显示“补摘要/重试”按钮

- **依据**：`src/videosummary/web/static/index.html:115` 原句 `resume-btn.hidden = !(data.stage === "failed")`；`app.py:181-199` 已支持 `done + 缺 summary` 入队。
- **观察**：API 能补摘要，但页面只在 `failed` 显示按钮；`done` 缺 summary 的常见场景没有入口，与设计“UI 提供重试/补摘要”不一致。
- **影响**：浏览器用户无法触发补摘要，只能手工调 API。
- **请求动作**：按钮条件改为 `failed` 或 `done 且 summary 未就绪`；补前端/接口测试。
- **状态**：`OPEN`（Minor）

### CR-M4-03 [Minor] `POST /api/jobs` 参数无类型/范围校验

- **依据**：`app.py:156` 原句 `params = {k: body[k] for k in PARAM_KEYS ...}`；只过滤 key，不校验 `chunk_seconds`/`overlap_seconds` 的类型/正数、`summarize` 的 bool。
- **观察**：`chunk_seconds="abc"` 或负数会 201 建任务，随后 pipeline 失败；`summarize="false"`（字符串）会被当作真值。
- **影响**：API 错误被推迟为任务失败，Web 用户看到 201 后 failed；契约不清晰。
- **请求动作**：用 Pydantic 模型校验类型/范围；非法 → 400；补用例。
- **状态**：`OPEN`（Minor）

## 3. 通过项

- host 仅回环（`validate_loopback_host` + CLI 调用），非回环拒绝；Web source URL-only；`{id}` 正则 + 路径包含。
- SSE per-job 锁内先订阅后快照；终态连接补发 `snapshot + done/failed`；静态页 `eventSource.close()`；DR-M4-08 已落地。
- `done + 缺 summary + LLM 未配置` → 409；LLM 已配置 → 入队；DR-M4-09 已落地。
- 静态页 `textContent`、无 `innerHTML`；REST 路由/单 Worker/重启恢复/失败路径/密钥检查均有测试。
- 77 测试通过（M1–M3 65 + M4 12）；`compileall` 通过；M1–M3 回归未破坏。
- M4 A-1/2/3/4/5（缺失场景）/6/7/8 均有测试覆盖。

## 4. 结论与下一动作

- 阻断项：Major 1（CR-M4-01），Minor 2（CR-M4-02/03）。
- 结论：**M4 Gate C R1 不通过**；不得进入 M4 Gate A。
- 下一动作：
  1. 修复 summary 有效性判定（复用 `summary_valid`），补失效 summary 用例；
  2. 静态页补 done 缺 summary 的按钮；
  3. 参数校验（可 Pydantic）；
  4. 提交 `M4-C1-code-response.md`，进入 **M4-C2**。
- 若 M4-C3 仍不通过：按流程输出分歧摘要。

## 5. 轮次记录

| 轮次 | 日期 | 基线 | 结论 | 未关闭 Major | 下一动作 |
|---|---|---|---|---|---|
| M4-C1 | 2026-11-24 | `dd1f6d3` / v1.12 | 不通过 | 1（CR-M4-01） | 修复后 M4-C2 |
