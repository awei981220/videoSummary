# R1 Gate D 响应（设计方提交）

> 提交方：设计方（设计 Agent）
> 对应评审报告：`docs/review/records/R1-design-review.md`
> 修订后基线：`docs/DESIGN.md` v1.1 @ `sha256:b416515c052811f10628f7af5d8c9f71502b30b30734a8c8f952f7e2c1ca71a1`
> 说明：DR-01/03/04/05 的方向性选择已由项目所有者（人工）于 2026-11-23 逐项敲定（五 Protocol；M1 一律跳过摘要；`-o` 即任务目录；fixture + 人工验收单），设计方据此修订。

## 1. 逐条响应

| Finding | 结论 | 依据（原文位置 + 原句） | 修改位置（文件:行） | 验证命令/输出 |
|---|---|---|---|---|
| DR-01 | 接受并修改 | `docs/DESIGN.md` v1.1 §2 决策表“接口清单（v1.1）：五个 Protocol：Ingest / Audio / Segmenter / ASR / Summarizer” | `docs/DESIGN.md:35-46`（决策表）、`52-69`（架构图五个接口）、`125-133`（Segmenter 四方法契约）、`172`（`audio/base.py` 入结构树） | 架构图与结构树交叉一致；代码侧已补 `audio/base.py`、Segmenter 补 `merge`/`signature`（见 R1-code-response CR-05/CR-06） |
| DR-02 | 接受并修改 | v1.1 §4.1.1“续跑契约”：`可续跑状态集 / 参数持久化 / run 复用规则 / 恢复语义 / 产物失效条件` | `docs/DESIGN.md:103-114`（续跑契约五条）、`88-99`（job.json 字段清单含 params） | 契约已枚举五项检查点；代码侧按契约实现（CR-01/CR-07） |
| DR-03 | 接受并修改 | v1.1 §2“M1 摘要行为（v1.1）：M1 一律跳过摘要并明确提示（无论 LLM 是否配置），摘要实现属 M2”；§6 M1 内容改为“pipeline 五阶段内核（summarize 为跳过桩）” | `docs/DESIGN.md:46`（决策）、`64-65`（架构图 M1 标注）、`141`（§4.3 M1 跳过）、`191`（M1 里程碑） | “四阶段”表述已消除，全部改为五阶段 + 跳过桩；README 同步（`README.md:25`） |
| DR-04 | 接受并修改 | v1.1 §4.1“任务目录契约：CLI `-o` 指向任务目录本身（job_id = 目录名）；Web 服务使用固定 jobs 根（默认 `~/.videosummary/jobs/`），job_id = `<yyyymmdd-hhmmss>-<随机4位>`” | `docs/DESIGN.md:73-78`（契约）、`88-99`（字段表）、`172`（storage 职责） | CLI 与服务布局统一为“任务目录”；代码侧 fail fast 护栏已实现（CR-02） |
| DR-05 | 接受并修改 | v1.1 §6.1–6.4：四个里程碑均为“输入→命令→期望→判定”验收单；M1 自动化部分固定为合成 fixture + mock ASR，真实视频部分为人工验收单 | `docs/DESIGN.md:198-233` | M1 验收单含可复现命令 `python -m pytest -q -p no:cacheprovider` 与 590–610s 人工核对点 |
| DR-06 | 接受并修改 | v1.1 §4.4：“精度口径：以 transcript.json 的浮点秒为准；transcript.txt 秒级、向下截断（floor），不四舍五入” | `docs/DESIGN.md:158-162` | 与现有实现 `src/videosummary/transcript.py` 一致（采纳现状并写死取整规则） |
| DR-07 | 接受并修改 | v1.1 §7 风险 1 展开为 M3 环境契约：检测顺序 / 解释器选择 / 自愈动作 / 失败提示 / 目录关系 | `docs/DESIGN.md:235-243` | 与实现现状（`deps.py` 便携缓存目录、`config.py` 的 `~/.videosummary`）对齐 |
| DR-08 | 接受并修改 | v1.1 §4.3：六段式字段（概览/要点/脉络/细节/观点/行动）+ 空值规则 + 切片单位（约 3000 字符、句边界、保留时间戳）+ 模板变量契约 | `docs/DESIGN.md:139-156` | M2 验收单（§6.2）按六段标题判定 |

## 2. 不接受项的理由

无。DR-01–DR-08 全部接受并修改。

## 3. 修改摘要（本轮）

- **设计文档**：v1.0 → v1.1。变更章节与逐条影响分析见 `docs/DESIGN.md:7-27`（§0 变更说明，依 R-13）。
- **代码**：配套实现见 `docs/review/records/R1-code-response.md`。
- **测试**：无直接关联（Gate D）；代码侧新增用例见代码响应。

## 4. 验证清单

- [x] 所有 Finding 已逐条响应（DR-01–DR-08，全部接受并修改）
- [x] 修改后有可复现命令与输出（§6 验收单给出命令与判定）
- [x] 单元测试通过（见 R1-code-response §4；当前环境无 pytest，以 `python -m unittest discover -s tests` 执行，24 用例全过）
- [x] 编译/静态检查通过（`python -m compileall -q src tests` 无错误）
- [x] 相关端到端/复现脚本——M1 自动化 fixture 为 §6.1 定义的验收内容，属 M1 收尾的 Gate A 范围，本轮未启动
- [x] 非目标未被引入（`docs/DESIGN.md` §3 不变；代码侧 grep 复核无越界）
- [x] 未删除/改写历史评审记录（R1 报告与基线保持原样；本响应为新增文件）
- [x] 已知悉：评审通过不等于推送授权，推送前需按 R-16 取得人工确认
