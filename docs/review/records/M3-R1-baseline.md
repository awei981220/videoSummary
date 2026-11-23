# M3 R1 设计评审基线

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`c46c99b`（`docs(design): DESIGN.md v1.8 —— M3 设计增量`）
> 设计基线：`docs/DESIGN.md` v1.8 @ `sha256:46d0a008ab5ee14b81a8ee12aaccb93ce8a79984b12c201e75e34ab9daf23292`
> 轮次：**M3-R1 / 3**。M3 为新里程碑范围，轮次与 M1/M2 分开计数。

## 1. 变更范围

```text
git diff --name-only b06b28a..c46c99b
docs/DESIGN.md
```

- 设计 v1.7 → v1.8：M3 CLI/打包/环境自检增量。
- 代码/测试：无 M3 改动；M1/M2 代码基线 `34d6cfa`，M2 的 48 个测试仍为当前回归基线。
- 仓库根 `prompts/` 尚未迁移；`pyproject.toml` 未改。

## 2. 评审范围

- §2 M3 CLI/打包决策行（`docs/DESIGN.md:130`）。
- §4.3 模板目录解析顺序（`:242`）。
- §4.5 CLI 契约：`run` / `resume` / `doctor [--fix]`、启动自检、退出码（`:276-288`）。
- §5 结构树：包内 `prompts/`（`:299-315`）。
- §6.3 M3 验收 A/B（`:376-395`）。
- §7.1 环境契约（`:406-411`）。
- 对照 D-15、D-17；D-12 结构。

## 3. 环境

| 项 | 值 |
|---|---|
| git HEAD | `c46c99b` |
| OS / Python | Windows / 3.14.6（评审）；真实 LLM 运行 3.13.13 |
| 外部工具 | ffmpeg/ffprobe 在 `~/.cache/video-to-summary/bin`；`v2s` 不在 PATH |
| M3 代码 | 未实现 |

## 4. 说明

- 本基线只用于 M3 Gate D R1；M1/M2 已验收结论不受影响。
- 评审只写 `docs/review/**`，不修改 `docs/DESIGN.md` 或代码。
