# M2 R1 设计评审基线

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`9a8be27`（`docs(design): DESIGN.md v1.3 —— M2 摘要链路设计增量`）
> 设计基线：`docs/DESIGN.md` v1.3 @ `sha256:7d015657a3ae59a5539ef1788e1071652fbfbc79b5a19fc83dcacb3465da50fa`
> 轮次：**M2-R1 / 3**。M1 的 Gate D R1–R3 已关闭；M2 是项目所有者本轮指定的新里程碑范围，按新评审对象计数（R-05 的“新范围”例外）。

## 1. 变更范围

```text
git diff --name-only 22c9ee2..9a8be27
docs/DESIGN.md
```

本轮只改设计文档，无代码/测试改动。M1 代码基线仍为 `22c9ee2`（`src/**` 未变）。

## 2. 评审范围

- §2 M2 摘要行为（v1.3 决策表第 71 行）。
- §4.1.1 规则 1/2/5（done 补摘要、params、summary/ 失效条件）。
- §4.3 摘要 map-reduce：Summarizer Protocol、LLM 配置/密钥、失败重试、片级缓存。
- §5 结构树（prompts/）。
- §6.2 M2 验收单（A mock LLM / B 真实 LLM）。

## 3. 环境与现状

| 项 | 值 |
|---|---|
| 工作目录 | `D:\kimi\Workspaces\videoSummary` |
| git HEAD | `9a8be27` |
| OS / Python | Windows / 3.14.6 |
| 设计文档 | v1.3，305 行 |
| M2 代码 | 尚未实现；现有 `summarize/openai_compat.py` 仍是 M1 桩（返回 `NotImplementedError`） |
| M1 测试 | 38 passed（M2 改动前，供回归参照） |

## 4. 相关既有契约

- `docs/review/REQUIREMENTS.md:120` D-11 原文：“逐字稿按时间窗切片（~3000 字/片）→ **各片并行摘要（map）** → 合并成六段式结构化摘要（reduce）→ 模板放在 `prompts/`（jinja2，可替换）。”
- `docs/DESIGN.md:71` v1.3：“配置 LLM 即执行摘要；未配置则跳过并明确提示……”
- `docs/DESIGN.md:140` v1.3 summary/ 失效条件。
- `docs/DESIGN.md:167` / `184-187` v1.3 map-reduce 与 Summarizer 契约。
- `docs/DESIGN.md:202` 片级缓存。
- `README.md:8` / `src/videosummary/cli.py:42` 现有 `--no-summary` 用户契约。

## 5. 说明

- 本基线只用于 M2 Gate D；M1 已验收结论不受影响。
- 评审只写 `docs/review/**`，不修改 `docs/DESIGN.md` 或产品代码。
