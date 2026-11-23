# R3 复现证据

`truncated_probe.py` 验证：WAV 头声明 10s、数据截断到约 1/3 时，真实
ffprobe 会返回约 3.33s，而不是盲信头部的 10s。这支撑 R3 对 CR-12
（sidecar 现场 probe 块自身时长）的复核。

```powershell
$env:PYTHONPATH='src'
python docs/review/records/evidence/r3/truncated_probe.py
```

预期：

```text
full: 10.0
truncated: 3.333313
=> 截断数据可被 probe 识别
```

只写 `docs/review/records/evidence/r3/work-trunc/`，不修改产品代码。
