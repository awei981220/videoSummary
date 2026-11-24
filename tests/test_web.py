"""M4 Web 服务自动化验收（docs/DESIGN.md v1.12 §6.4A，八条断言 + DR-M4-08/09）。

注入缝（延续 M1–M3 纪律，禁止 monkeypatch）：
- create_app(runner=JobRunner(pipeline_fn=fake), jobs_root=临时目录, config=, id_fn=)
- ASGI 测试客户端（fastapi.testclient.TestClient），不监听真实端口；
- SSE 在 runner 层（subscribe/publish）与 HTTP 层（终态任务流）分别验证。
"""

import json
import re
import threading
import time
import unittest
from pathlib import Path

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）

try:
    from fastapi.testclient import TestClient

    from videosummary.config import Config, LLMConfig
    from videosummary.models import JobStage
    from videosummary.storage.jobs import Job
    from videosummary.summarize.openai_compat import OpenAICompatSummarizer, _hash_text
    from videosummary.web.app import JOB_ID_RE, create_app, validate_loopback_host
    from videosummary.web.runner import JobRunner

    _TEST_CFG = Config(llm=LLMConfig(base_url="https://x.invalid", api_key="k", model="m"))
except ImportError:  # 托管 Python 无 fastapi 时 Web 用例跳过（包依赖见 pyproject）
    TestClient = None

VALID_URL = "https://example.com/video"

#: 过 validate_sections 的六段式摘要（与 tests/test_doctor.py 同一份）
SIX_SECTION_MD = "## 概览\n有。\n\n## 要点\n- 有\n\n## 脉络\n[00:00:01] 有。\n\n## 细节\n有。\n\n## 观点\n无\n\n## 行动\n无\n"


def _write_valid_summary(d: Path, cfg: "Config") -> None:
    """写出「有效摘要」全套产物（CR-M4-01 后 no-op 的前提）：transcript.json
    （空 segments）+ 六段 summary.md + 与当前配置签名一致的 summary/summary_key.json。"""
    (d / "transcript.json").write_text(
        json.dumps({"metadata": {}, "segments": [], "text": "x"}, ensure_ascii=False),
        encoding="utf-8",
    )
    (d / "summary.md").write_text(SIX_SECTION_MD, encoding="utf-8")
    (d / "summary").mkdir(exist_ok=True)
    key = OpenAICompatSummarizer(cfg.llm).summary_key(_hash_text(json.dumps([], ensure_ascii=False)))
    (d / "summary" / "summary_key.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _fake_pipeline(gate: threading.Event | None = None, fail: bool = False, started: list | None = None):
    """假 pipeline：走阶段事件、按 summarize 参数写产物；可注入阻塞/失败。"""

    def fake(source, output, on_event=None, **params):
        output = Path(output)
        job = Job.load_existing(output)
        if started is not None:
            started.append(output.name)
        job.set_stage(JobStage.DOWNLOADING)
        if on_event:
            on_event(JobStage.DOWNLOADING, "fake 下载")
        if gate is not None:
            gate.wait(timeout=10)
        if fail:
            job.set_stage(JobStage.FAILED, error="fake 失败")
            raise RuntimeError("fake 失败")
        (output / "transcript.txt").write_text("逐字稿内容", encoding="utf-8")
        if params.get("summarize", True):
            (output / "summary.md").write_text("## 概览\n有\n", encoding="utf-8")
        job.set_stage(JobStage.DONE)
        return output / "transcript.txt"

    return fake


@unittest.skipUnless(TestClient, "需要 fastapi（pip install . 或 PYTHONPATH=src + fastapi）")
class TestWebApi(unittest.TestCase):
    def setUp(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "jobs"
        self._runners: list = []

    def tearDown(self):
        for r in self._runners:
            r.wait_idle()  # 等 Worker 收尾，避免 Windows 句柄占用临时目录
        self._tmp.cleanup()

    def _app(self, *, pipeline=None, config=None, id_fn=None):
        runner = JobRunner(self.root, pipeline_fn=pipeline or _fake_pipeline())
        self._runners.append(runner)
        app = create_app(
            runner=runner, jobs_root=self.root,
            config=config or _TEST_CFG,
            id_fn=id_fn,
        )
        return TestClient(app), runner

    def _wait_stage(self, client, job_id, stages, timeout=10.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            stage = client.get(f"/api/jobs/{job_id}").json()["stage"]
            if stage in stages:
                return stage
            time.sleep(0.05)
        self.fail(f"{job_id} 未在 {timeout}s 内进入 {stages}")

    # ---- A-1：创建任务 / id 规格 / 安全边界（DR-M4-01/05/06）----

    def test_create_job_and_security_boundaries(self):
        client, _ = self._app()
        resp = client.post("/api/jobs", json={"source": VALID_URL})
        self.assertEqual(resp.status_code, 201)
        job = resp.json()
        self.assertTrue(JOB_ID_RE.match(job["id"]), job["id"])
        self.assertEqual(job["stage"], "queued")
        # source 为空 / 非 URL → 400（DR-M4-05）
        self.assertEqual(client.post("/api/jobs", json={"source": ""}).status_code, 400)
        self.assertEqual(client.post("/api/jobs", json={"source": "/etc/passwd"}).status_code, 400)
        self.assertEqual(client.post("/api/jobs", json={"source": "D:/v.mp4"}).status_code, 400)
        # 非法 id（不符正则 / 含路径穿越）一律 404（DR-M4-06）
        for bad in ("../etc", "20240101-0000", "20240101-000000-ABCD", "x" * 30):
            self.assertEqual(client.get(f"/api/jobs/{bad}").status_code, 404, bad)
            self.assertEqual(client.post(f"/api/jobs/{bad}/resume").status_code, 404, bad)
        # 非回环 host 拒绝启动（DR-M4-01）
        for bad_host in ("0.0.0.0", "192.168.1.10", "::"):
            with self.assertRaises(ValueError, msg=bad_host):
                validate_loopback_host(bad_host)
        for ok_host in ("127.0.0.1", "localhost", "::1"):
            validate_loopback_host(ok_host)

    def test_job_id_collision_retry(self):
        client, _ = self._app()
        first = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, first, {"done"})  # 等首个任务收尾，再建第二个 app
        seq = iter([first, "20990101-000000-abcd"])  # 第一次碰撞，第二次成功
        client2, _ = self._app(id_fn=lambda: next(seq))
        resp = client2.post("/api/jobs", json={"source": VALID_URL})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["id"], "20990101-000000-abcd")

    def test_create_job_param_validation(self):
        """CR-M4-03：POST /api/jobs 参数类型/范围校验，非法 → 422（FastAPI 校验标准码）。"""
        client, _ = self._app()
        bad_bodies = [
            {"source": VALID_URL, "chunk_seconds": "abc"},   # 类型错误
            {"source": VALID_URL, "chunk_seconds": -5},      # 范围错误（须 > 0）
            {"source": VALID_URL, "overlap_seconds": -1},    # 范围错误（须 >= 0）
            {"source": VALID_URL, "summarize": "false"},     # StrictBool 拒绝字符串
            {"source": VALID_URL, "hotwords": "关键词"},      # list[str] 拒绝裸字符串
        ]
        for body in bad_bodies:
            self.assertEqual(client.post("/api/jobs", json=body).status_code, 422, body)
        # 合法参数 → 201，且随任务持久化（§4.1.1）
        resp = client.post(
            "/api/jobs",
            json={"source": VALID_URL, "chunk_seconds": 600, "overlap_seconds": 2, "summarize": False},
        )
        self.assertEqual(resp.status_code, 201)
        params = resp.json()["params"]
        self.assertEqual(params["chunk_seconds"], 600)
        self.assertEqual(params["overlap_seconds"], 2)
        self.assertEqual(params["summarize"], False)

    # ---- A-2：端到端（fake pipeline）----

    def test_end_to_end_done_and_artifacts(self):
        client, _ = self._app()
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, job_id, {"done"})
        detail = client.get(f"/api/jobs/{job_id}").json()
        # fake pipeline 的摘要不过六段/key 校验，summary_valid 如实为 False（CR-M4-04）
        self.assertEqual(
            detail["artifacts"],
            {"transcript": True, "summary": True, "summary_valid": False},
        )
        self.assertEqual(client.get(f"/api/jobs/{job_id}/transcript").text, "逐字稿内容")
        self.assertIn("## 概览", client.get(f"/api/jobs/{job_id}/summary").text)
        # 未就绪 404：summarize=false 的任务无 summary.md
        job2 = client.post("/api/jobs", json={"source": VALID_URL, "summarize": False}).json()["id"]
        self._wait_stage(client, job2, {"done"})
        self.assertEqual(client.get(f"/api/jobs/{job2}/summary").status_code, 404)

    # ---- A-3：SSE（snapshot 回放 / 终态关闭 / 竞态不丢 / DR-M4-08）----

    def test_sse_snapshot_events_no_loss(self):
        """DR-M4-04：订阅与快照在同一把锁内；订阅后发布的事件必达。"""
        client, runner = self._app()
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, job_id, {"done"})
        # 订阅已终态任务：快照即终态；订阅后发布的事件仍入队（不丢）
        q, snap = runner.subscribe(job_id)
        self.assertEqual(snap["stage"], "done")
        runner.publish(job_id, "stage", {"job_id": job_id, "stage": "done", "detail": "extra"})
        item = q.get(timeout=2)
        self.assertIsNotNone(item)
        self.assertEqual(item[0], "stage")

    def test_sse_stream_terminal_job_snapshot_then_done(self):
        """DR-M4-08：连接已终态任务 → snapshot 后补发终态事件并关闭流。"""
        client, _ = self._app()
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, job_id, {"done"})
        with client.stream("GET", f"/api/jobs/{job_id}/events") as resp:
            self.assertEqual(resp.status_code, 200)
            body = "".join(resp.iter_text())  # 流关闭后自然读完
        self.assertIn("event: snapshot", body)
        self.assertIn("event: done", body)

    def test_sse_inflight_stage_sequence(self):
        """运行中订阅：snapshot(queued) 之后收到 stage 序列与 done，流关闭。"""
        client, runner = self._app(pipeline=_fake_pipeline(gate=None))
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        # 重新构造：任务已被上面的 post 跑完；改为手工建任务再订阅再入队
        manual = "20990102-000000-ef01"
        Job.create(self.root / manual, VALID_URL, {"summarize": True})
        q, snap = runner.subscribe(manual)
        self.assertEqual(snap["stage"], "queued")
        self.assertTrue(runner.enqueue(manual))
        events = []
        while True:
            item = q.get(timeout=10)
            if item is None:
                break
            events.append(item)
        names = [e for e, _ in events]
        self.assertIn("stage", names)  # downloading 等阶段事件
        self.assertEqual(events[-1][0], "done")  # 终态事件收尾
        self.assertEqual(events[-1][1]["stage"], "done")

    # ---- A-4：单 Worker 串行 ----

    def test_single_worker_serial(self):
        gate = threading.Event()
        started: list[str] = []
        client, _ = self._app(pipeline=_fake_pipeline(gate=gate, started=started))
        j1 = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        j2 = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        deadline = time.time() + 5
        while not started and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(started, [j1])  # 只有第一个在跑
        time.sleep(0.3)  # 给第二个“机会”——串行语义下不得启动
        self.assertEqual(started, [j1])
        self.assertEqual(client.get(f"/api/jobs/{j2}").json()["stage"], "queued")
        # 运行中 resume → 409；产物未就绪 404
        self.assertEqual(client.post(f"/api/jobs/{j1}/resume").status_code, 409)
        self.assertEqual(client.get(f"/api/jobs/{j1}/transcript").status_code, 404)
        gate.set()
        self._wait_stage(client, j1, {"done"})
        self._wait_stage(client, j2, {"done"})
        self.assertEqual(started, [j1, j2])  # 严格 FIFO

    # ---- A-5：重启恢复 + resume 语义（DR-M4-03/09）----

    def test_restart_recovery_and_resume_semantics(self):
        # 预置非终态任务（模拟服务中断现场）
        stale = "20990103-000000-0a0a"
        job = Job.create(self.root / stale, VALID_URL, {"summarize": True})
        job.set_stage(JobStage.TRANSCRIBING)
        # 预置 done 任务（产物齐全且摘要有效——CR-M4-01 后 no-op 需过六段/key 校验）
        done_id = "20990103-000000-0b0b"
        d = self.root / done_id
        Job.create(d, VALID_URL, {"summarize": True})
        (d / "transcript.txt").write_text("x", encoding="utf-8")
        _write_valid_summary(d, _TEST_CFG)
        Job.load_existing(d).set_stage(JobStage.DONE)

        client, _ = self._app()  # create_app 触发重启扫描
        recovered = client.get(f"/api/jobs/{stale}").json()
        self.assertEqual(recovered["stage"], "failed")
        self.assertIn("服务重启中断", recovered["error"])
        # failed → resume 重新入队并跑至 done
        self.assertEqual(client.post(f"/api/jobs/{stale}/resume").status_code, 200)
        self._wait_stage(client, stale, {"done"})
        # done 产物齐全 → no-op
        resp = client.post(f"/api/jobs/{done_id}/resume")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "no-op")
        # CR-M4-04：有效摘要 → summary_valid=True
        detail = client.get(f"/api/jobs/{done_id}").json()
        self.assertTrue(detail["artifacts"]["summary_valid"])

    def test_resume_done_missing_summary(self):
        """DR-M4-03/09：done + summarize=true + 缺 summary.md 的补摘要语义。"""
        missing = "20990104-000000-0c0c"
        d = self.root / missing
        Job.create(d, VALID_URL, {"summarize": True})
        (d / "transcript.txt").write_text("x", encoding="utf-8")
        Job.load_existing(d).set_stage(JobStage.DONE)
        # LLM 未配置 → 409 且 detail 可读（DR-M4-09）
        client_no_llm, _ = self._app(config=Config())
        resp = client_no_llm.post(f"/api/jobs/{missing}/resume")
        self.assertEqual(resp.status_code, 409)
        self.assertIn("未配置 LLM", resp.json()["detail"])
        # LLM 已配置 → 入队补摘要，fake 写出 summary.md（DR-M4-03）
        client, _ = self._app()
        self.assertEqual(client.post(f"/api/jobs/{missing}/resume").status_code, 200)
        self._wait_stage(client, missing, {"done"})
        self.assertTrue((d / "summary.md").is_file())

    def test_resume_done_invalid_summary_requeues(self):
        """CR-M4-01：done + summary.md 存在但失效（六段/key 不符）→ 重新入队补摘要，非 no-op。"""
        job_id = "20990105-000000-0d0d"
        d = self.root / job_id
        Job.create(d, VALID_URL, {"summarize": True})
        (d / "transcript.txt").write_text("x", encoding="utf-8")
        (d / "transcript.json").write_text(
            json.dumps({"metadata": {}, "segments": [], "text": "x"}, ensure_ascii=False),
            encoding="utf-8",
        )
        (d / "summary.md").write_text("not a valid summary", encoding="utf-8")  # 存在但失效
        Job.load_existing(d).set_stage(JobStage.DONE)

        client, _ = self._app()
        # CR-M4-04：API 详情区分「存在」与「有效」——summary=True 但 summary_valid=False
        detail = client.get(f"/api/jobs/{job_id}").json()
        self.assertTrue(detail["artifacts"]["summary"])
        self.assertFalse(detail["artifacts"]["summary_valid"])
        resp = client.post(f"/api/jobs/{job_id}/resume")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "queued")  # 不是 no-op
        self._wait_stage(client, job_id, {"done"})
        self.assertEqual(  # fake pipeline 重建，垃圾内容被覆写
            (d / "summary.md").read_text(encoding="utf-8"), "## 概览\n有\n"
        )

    # ---- A-6：失败路径 ----

    def test_failure_path(self):
        client, runner = self._app(pipeline=_fake_pipeline(fail=True))
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, job_id, {"failed"})
        detail = client.get(f"/api/jobs/{job_id}").json()
        self.assertIn("fake 失败", detail["error"])
        # SSE：连接 failed 任务 → snapshot + failed 事件后流关闭
        with client.stream("GET", f"/api/jobs/{job_id}/events") as resp:
            body = "".join(resp.iter_text())
        self.assertIn("event: snapshot", body)
        self.assertIn("event: failed", body)

    # ---- A-7：静态页 ----

    def test_static_page(self):
        client, _ = self._app()
        resp = client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.text
        self.assertIn("EventSource", html)
        self.assertIn(".close()", html)  # DR-M4-02：终态后关闭流
        self.assertNotIn(".innerHTML", html)  # DR-M4-07：无 innerHTML 拼接
        self.assertIn("artifacts.summary_valid", html)  # CR-M4-02/04：done 缺摘要/失效摘要的「补摘要」入口（有效性判定）
        # AR-M4-05：显式前景/背景色（浅色默认 + dark 媒体查询），防白底白字
        self.assertIn("background: #ffffff", html)
        self.assertIn("color: #1f2328", html)
        self.assertIn("prefers-color-scheme: dark", html)

    # ---- A-8：api_key 零泄漏 ----

    def test_no_api_key_in_responses(self):
        secret = "sk-testsecret-m4"
        client, _ = self._app(
            config=Config(llm=LLMConfig(base_url="https://x.invalid", api_key=secret, model="m"))
        )
        job_id = client.post("/api/jobs", json={"source": VALID_URL}).json()["id"]
        self._wait_stage(client, job_id, {"done"})
        for path in ("/api/jobs", f"/api/jobs/{job_id}", "/"):
            self.assertNotIn(secret, client.get(path).text, path)


if __name__ == "__main__":
    unittest.main()
