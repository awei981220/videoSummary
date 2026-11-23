# R1/R2/R3 评审证据

本目录保存 R1/R2/R3 报告与 Gate A 验收引用的最小复现脚本与产物。运行前在**工作区根目录**设置：

```powershell
$env:PYTHONPATH='src'
```

R2 的续跑边界证据见 [`r2/README.md`](r2/README.md)；R3 的真实 ffprobe 截断校验见 [`r3/README.md`](r3/README.md)；M1 验收证据见 [`m1/`](m1/)。

## CR-01 旧分块复用

```powershell
python docs/review/records/evidence/cr01_stale_chunk.py
```

预期关键输出：

```text
plans(600s): [(0, 0.0, 605.0, 0.0, 600.0), (1, 595.0, 1205.0, 600.0, 1200.0), (2, 1195.0, 1800.0, 1200.0, 1800.0)]
returned: ['chunk_0000.wav', 'chunk_0001.wav', 'chunk_0002.wav']
slice_calls: 0
```

含义：续跑时按文件名复用了第一次 300s 的旧块，没有按 600s 计划重新切块。

## CR-02 job.json 参数缺失 / source 不更新

```powershell
python docs/review/records/evidence/cr02_job_params.py
```

预期关键输出：

```text
job.json keys: ['created_at', 'error', 'id', 'progress', 'source', 'stage', 'updated_at']
load_existing 后 source: https://www.bilibili.com/video/BV_original
```

含义：`job.json` 没有 `chunk_seconds`/`overlap_seconds`/`language`/`hotwords`/`summarize`；复用目录不会更新 `source`。

## CR-04 ASR 回退文本被丢弃

```powershell
python docs/review/records/evidence/cr04_fallback_drop.py
```

预期关键输出：

```text
chunk1 window_start: 595.0 trust_start: 600.0
merged: []
text dropped: True
```

含义：无 `sentence_info` 时，第 2 块整段文本的全局起点 595 落在信任区 `[600,1200)` 外，被过滤。

## 说明

- 脚本只做纯逻辑/临时文件复现，不修改 `src/**`、`tests/**`。
- `work-cr01/`、`work-cr02/` 是运行时产物目录，可删除后重跑。
- 若目录写入失败，先确认当前 DSH 会话对 `docs/review/` 有写权限；源码目录的写入限制见 `R1-baseline.md` §5。
