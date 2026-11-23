# R2 Gate A 验收基线（AC-01 整改后）

> 日期：2026-11-23 ｜ 评审方：DSH 评审 Agent
> 对应提交：`4019759`（响应文档）；整改代码/测试提交 `a98ddaf`
> 代码基线：`1699bc3`（`src/**` 自该提交起无改动）；设计 v1.2 `f1a7ecc9…`
> 说明：Gate A 第 2 轮，不是 Gate D/C 的第 4 轮。

## 1. 变更范围

```text
git diff --name-only 1699bc3..HEAD -- src docs/DESIGN.md pyproject.toml README.md
（空）
```

本轮只改：
- `tests/test_e2e_fixture.py`（新增中断用例、强化全部重切断言）；
- `docs/review/records/evidence/m1/AC-01-automated-fixture.md`（命令/验收表/修订说明）；
- `docs/review/records/evidence/m1/AC-01-real-video.md`（追加修订说明）；
- `docs/review/records/R1-acceptance-response.md`。

## 2. 环境与测试

| 项 | 值 |
|---|---|
| 当前评审 Python | 3.14.6 |
| 真实视频运行 Python | 3.13.13（venv，证据不变） |
| pytest | 9.0.3 |
| 自动化测试 | 完全权限下 38 passed；fixture 2 tests OK |
| 编译 | `compileall` 退出码 0 |

```text
$env:PYTHONPATH='src'; python -m pytest -q -p no:cacheprovider
38 passed in 6.56s
```

```text
$env:PYTHONPATH='src'; python -m unittest discover -s tests -p test_e2e_fixture.py -v
Ran 2 tests in 3.192s
OK
```

## 3. 证据哈希

| 文件 | SHA-256 |
|---|---|
| `tests/test_e2e_fixture.py` | `027c8e1f0348bc5cca47ab23896598b03f101f7bdc1c7b3eb380c6d11f1cb2a2` |
| `docs/review/records/R1-acceptance-response.md` | `19bbe48ae69a22554209a81306a80a6a12ef698f135c17a399509340060114e5` |
| `docs/review/records/evidence/m1/AC-01-automated-fixture.md` | `b6bb17dc175200de47cf025dbd9248bd6df0321d57faf99b91deb4176877400c` |
| `docs/review/records/evidence/m1/AC-01-real-video.md` | `08dd3170357abb368b66bb8dec0d6264e54212408ede3f63b98a1d4504aaba95` |

真实视频实际产物未变（与 R1 验收基线一致）：
`job.json` `64a6d50e…`、`run.json` `c7a6530e…`、`transcript.json` `23af7cf0…`、`transcript.txt` `fcc7f5c8…`。

## 4. 推送范围提示

当前 `main` 领先 `origin/main` 13 个提交：

```text
origin/main = 3a16568
HEAD        = 4019759
range       = origin/main..HEAD
```

实际推送前，Gate A R2 报告提交后 HEAD 会再前进一个提交；R-16 确认时以当时的
`git rev-parse HEAD` 与 `git remote -v` 为准。

## 5. 说明

- `.acceptance/` 仍被 `.gitignore` 忽略，大媒体不入库；证据副本与本地实际产物哈希一致。
- Gate D/C 仍以 `R3-baseline.md` 为准。
