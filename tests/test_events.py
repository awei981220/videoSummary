"""M5 可观测性自动化验收（docs/DESIGN.md v1.15 §6.5A）：events.log + LLM 调用级事件。

- 注入层级（DR-M5-01）：fake transport（HTTP 层）+ sleep_fn，走生产重试路径；
  禁止 monkeypatch（与 M1–M4 同一纪律）。
- 覆盖：A1 schema/run_id/seq/终态行、A2 生产重试路径 LLM 事件（含 reduce 与
  生产默认路径接线 DR-M5-08）、A3 429 Retry-After（秒数/HTTP-date/无头）、
  A4 失败 run.json + 脱敏哨兵（DR-M5-04）、A5 日志旁路（DR-M5-06/09）、
  A6 崩溃半行容错（DR-M5-07）、A7 超时默认值 120s。

pipeline 级用例沿用 M2 fixture（需 ffmpeg/ffprobe，无则跳过）；
summarizer 级用例不需要 ffmpeg。
"""

import json
import os
import re
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）
from test_summarize import (
    FFMPEG,
    FFPROBE,
    SIX_SECTION_MD,
    ChatRecorder,
    LongMockASR,
    MockSummarizer,
    _make_fixture,
)
from videosummary.config import LLMConfig, load_config
from videosummary.events import read_events
from videosummary.models import Segment
from videosummary.pipeline import run_pipeline
from videosummary.storage.jobs import Job
from videosummary.summarize.openai_compat import OpenAICompatSummarizer

FAKE_CFG = LLMConfig(base_url="https://example.invalid/v1", api_key="sk-test1234", model="m1")
SENTINEL = "SENTINEL-XYZ-RESPONSE-BODY"
RAW_SENTINEL = "RAW-SENTINEL-TIMEOUT-XYZ"  # AR-M5-01：底层原文不得进持久化 error


class FakeResp:
    """transport 契约响应：status_code / headers / json() / text。

    raw_text 用于模拟 200 非法 JSON（json() 抛 JSONDecodeError，CR-M5-04）。
    """

    def __init__(self, status: int, body: dict | None = None, headers: dict | None = None,
                 raw_text: str | None = None):
        self.status_code = status
        self.headers = headers or {}
        self._body = body if body is not None else {}
        self._raw_text = raw_text
        self.text = raw_text if raw_text is not None else json.dumps(self._body, ensure_ascii=False)

    def json(self):
        if self._raw_text is not None:
            return json.loads(self._raw_text)  # 非法 JSON 在此抛 JSONDecodeError
        return self._body


class FakeTransport:
    """按 (kind, 片序号) 编排响应脚本；序列耗尽后重复最后一项。

    action："ok" → 200 + 合法内容；(status, headers) → 对应错误响应；Exception → 抛出。
    """

    def __init__(self):
        self.calls: list[tuple[str, int | None]] = []
        self.script: dict[tuple[str, int | None], list] = {}
        self.timeouts: list[float | None] = []  # v1.17：记录每次请求的 timeout 实参
        self._lock = threading.Lock()

    def set_script(self, kind: str, slice_no: int | None, actions: list) -> None:
        self.script[(kind, slice_no)] = list(actions)

    def __call__(self, method, url, *, headers=None, json=None, timeout=None):
        with self._lock:
            self.timeouts.append(timeout)
        prompt = json["messages"][0]["content"]
        kind = "reduce" if "六段式结构化摘要" in prompt else "map"
        slice_no = None
        if kind == "map":
            slice_no = int(re.search(r"第 (\d+) /", prompt).group(1))
        with self._lock:
            self.calls.append((kind, slice_no))
            seq = self.script.get((kind, slice_no))
            if seq and len(seq) > 1:
                action = seq.pop(0)
            elif seq:
                action = seq[0]
            else:
                action = "ok"
        if isinstance(action, Exception):
            raise action
        if isinstance(action, FakeResp):
            return action
        if action == "ok":
            content = SIX_SECTION_MD if kind == "reduce" else f"片纪要{slice_no}"
            return FakeResp(200, {"choices": [{"message": {"content": content}}]})
        status, resp_headers, body = action
        return FakeResp(status, body, resp_headers)


def _summarizer(transport: FakeTransport, sleeps: list | None = None, **cfg_overrides) -> OpenAICompatSummarizer:
    cfg = LLMConfig(
        base_url=FAKE_CFG.base_url,
        api_key=FAKE_CFG.api_key,
        model=FAKE_CFG.model,
        max_retries=cfg_overrides.pop("max_retries", 3),
        map_workers=cfg_overrides.pop("map_workers", 1),
        timeout_seconds=cfg_overrides.pop("timeout_seconds", 120),
    )
    return OpenAICompatSummarizer(
        cfg, transport=transport, sleep_fn=(sleeps.append if sleeps is not None else (lambda s: None)),
        **cfg_overrides,
    )


def _llm_events(out: Path) -> list[dict]:
    return [e for e in read_events(out / "events.log") if e["event_type"] == "llm"]


@unittest.skipUnless(FFMPEG and FFPROBE, "需要 ffmpeg/ffprobe 可用")
class TestEventsPipeline(unittest.TestCase):
    """pipeline 级用例（M2 fixture，5 片 transcript）。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.media = tmp / "fixture.wav"
        _make_fixture(self.media)
        self.out = tmp / "out"

    def tearDown(self):
        self._tmp.cleanup()

    # ---- A1：events.log schema / run_id / seq / 终态行 / resume 追加 ----
    def test_events_log_schema_and_run_boundary(self):
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=MockSummarizer())
        events = read_events(self.out / "events.log")
        self.assertGreater(len(events), 0)
        for e in events:
            for key in ("v", "ts", "run_id", "seq", "event_type", "stage"):
                self.assertIn(key, e)
            self.assertEqual(e["v"], 1)
        self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))
        self.assertEqual(len({e["run_id"] for e in events}), 1)  # 同一执行 run_id 一致
        stages = [e["stage"] for e in events if e["event_type"] == "stage"]
        self.assertEqual(stages[0], "downloading")
        self.assertEqual(stages[-1], "done")  # 终态行
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        run_manifest = json.loads((self.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run_manifest["status"], "done")

        # resume（全缓存复用）：事件追加且带新 run_id
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=MockSummarizer())
        events2 = read_events(self.out / "events.log")
        self.assertGreater(len(events2), len(events))
        run_ids = [e["run_id"] for e in events2]
        self.assertEqual(len(set(run_ids)), 2)  # 两次执行边界可分
        self.assertEqual(len({e["run_id"] for e in events2[len(events):]}), 1)

    # ---- A1（失败路径，DR-M5-10）：failed 终态行必须存在 ----
    def test_failed_terminal_event(self):
        chat = ChatRecorder(fail_on_slice=2)
        summarizer = OpenAICompatSummarizer(FAKE_CFG, chat_fn=chat)
        with self.assertRaises(RuntimeError):
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=summarizer)
        events = read_events(self.out / "events.log")
        self.assertEqual(events[-1]["stage"], "failed")
        self.assertEqual(events[-1]["event_type"], "stage")

    # ---- A2：LLM 调用级事件走生产重试路径（fake transport，DR-M5-01/03）----
    def test_llm_events_production_retry_path(self):
        transport = FakeTransport()
        transport.set_script("map", 2, [(500, {}, {}), (500, {}, {}), "ok"])
        sleeps: list[float] = []
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=_summarizer(transport, sleeps))
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")

        llm = _llm_events(self.out)
        slice2 = [e for e in llm if e["kind"] == "map" and e["slice_index"] == 1]
        self.assertEqual([e["attempt"] for e in slice2], [1, 2, 3])
        self.assertEqual([e["result"] for e in slice2], ["retry", "retry", "ok"])
        self.assertEqual([e["error_kind"] for e in slice2[:2]], ["http_5xx", "http_5xx"])
        self.assertEqual([e["wait_s"] for e in slice2[:2]], [1.0, 2.0])  # 指数退避
        self.assertEqual(sleeps, [1.0, 2.0])  # sleep_fn 记录（map_workers=1 串行）
        for e in llm:
            self.assertGreaterEqual(e["elapsed_s"], 0)
            self.assertEqual(e["stage"], "summarizing")  # DR-M5-11
        reduce_events = [e for e in llm if e["kind"] == "reduce"]
        self.assertEqual(len(reduce_events), 1)
        self.assertIsNone(reduce_events[0]["slice_index"])  # DR-M5-03
        self.assertEqual(reduce_events[0]["result"], "ok")

        # 脱敏：日志全文无 api_key、无响应体
        raw = (self.out / "events.log").read_text(encoding="utf-8")
        self.assertNotIn("sk-test1234", raw)

    # ---- A2（生产默认路径接线，DR-M5-08）：不显式传 summarizer ----
    def test_default_path_auto_wiring(self):
        env_backup = {k: os.environ.get(k) for k in (
            "VIDEOSUMMARY_LLM_BASE_URL", "VIDEOSUMMARY_LLM_API_KEY", "VIDEOSUMMARY_LLM_MODEL")}
        os.environ["VIDEOSUMMARY_LLM_BASE_URL"] = FAKE_CFG.base_url
        os.environ["VIDEOSUMMARY_LLM_API_KEY"] = FAKE_CFG.api_key
        os.environ["VIDEOSUMMARY_LLM_MODEL"] = FAKE_CFG.model
        try:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         llm_transport=FakeTransport(), llm_sleep_fn=lambda s: None)
        finally:
            for k, v in env_backup.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertTrue((self.out / "summary.md").exists())
        llm = _llm_events(self.out)
        self.assertGreater(len(llm), 0)  # 默认路径产出 LLM 事件
        self.assertTrue(any(e["kind"] == "reduce" for e in llm))

    # ---- A4：失败 run.json + 脱敏哨兵（DR-M5-04）----
    def test_failure_run_json_and_sanitization(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [(400, {}, {"error": SENTINEL})])
        with self.assertRaises(RuntimeError) as ctx:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport))
        self.assertIn("片 1/5", str(ctx.exception))  # 失败片定位

        run_manifest = json.loads((self.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run_manifest["status"], "failed")
        self.assertEqual(run_manifest["failed_stage"], "summarizing")
        self.assertIn("片 1/5", run_manifest["error"])

        for artifact in ("job.json", "run.json", "events.log"):
            content = (self.out / artifact).read_text(encoding="utf-8")
            self.assertNotIn(SENTINEL, content, f"{artifact} 不得含响应体")
            self.assertNotIn("sk-test1234", content, f"{artifact} 不得含 api_key")

    # ---- A4（reduce 失败定位，DR-M5-03）----
    def test_reduce_failure_location(self):
        transport = FakeTransport()
        transport.set_script("reduce", None, [(500, {}, {})])  # 恒失败
        with self.assertRaises(RuntimeError) as ctx:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport, max_retries=1))
        self.assertIn("reduce 阶段", str(ctx.exception))
        llm = _llm_events(self.out)
        reduce_events = [e for e in llm if e["kind"] == "reduce"]
        self.assertEqual([e["result"] for e in reduce_events], ["retry", "giveup"])
        self.assertIsNone(reduce_events[-1]["slice_index"])

    # ---- A5：日志旁路（DR-M5-06/09）----
    def test_event_writer_failure_does_not_break_pipeline(self):
        def bad_writer(event):
            raise OSError("disk full")

        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=MockSummarizer(), event_writer=bad_writer)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")
        self.assertTrue((self.out / "summary.md").exists())

    def test_event_hook_failure_does_not_break_summarize(self):
        def bad_hook(event):
            raise RuntimeError("hook bug")

        transport = FakeTransport()
        summarizer = _summarizer(transport, event_hook=bad_hook)
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=summarizer)
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")

    # ---- A6：崩溃半行容错（DR-M5-07）----
    def test_read_events_tolerates_trailing_half_line(self):
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=MockSummarizer())
        log = self.out / "events.log"
        before = read_events(log)
        with log.open("a", encoding="utf-8") as f:
            f.write('{"v": 1, "ts": "broken-half-line')  # 崩溃半行（无换行/未闭合）
        after = read_events(log)
        self.assertEqual(after, before)  # 半行被跳过，此前事件不受影响

    # ---- CR-M5-01/03：map 并发下 writer 串行、行完整、seq 单调 ----
    def test_concurrent_map_writer_serialized(self):
        transport = FakeTransport()  # 全部 ok；map_workers=4 并发产 LLM 事件
        inflight = [0, 0]  # [当前在飞, 历史最大]

        def slow_writer(event):
            inflight[0] += 1
            inflight[1] = max(inflight[1], inflight[0])
            time.sleep(0.01)
            inflight[0] -= 1

        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=_summarizer(transport, map_workers=4),
                     event_writer=slow_writer)
        self.assertEqual(inflight[1], 1)  # EventSink 串行化 writer（锁覆盖写）
        self.assertEqual(Job.load_existing(self.out).read()["stage"], "done")

    # ---- CR-M5-02/04：200 非法 JSON / 缺 choices → giveup + invalid_response ----
    def test_malformed_200_json(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [FakeResp(200, raw_text="{broken-json")])
        with self.assertRaises(RuntimeError) as ctx:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport))
        self.assertIn("响应结构非法", str(ctx.exception))
        llm = _llm_events(self.out)
        giveups = [e for e in llm if e["result"] == "giveup"]
        self.assertEqual(len(giveups), 1)
        self.assertEqual(giveups[0]["error_kind"], "invalid_response")
        self.assertNotIn("broken-json",
                         (self.out / "events.log").read_text(encoding="utf-8"))  # 无响应体

    def test_200_missing_choices(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [FakeResp(200, {})])  # 合法 JSON 但无 choices
        with self.assertRaises(RuntimeError):
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport))
        llm = _llm_events(self.out)
        giveups = [e for e in llm if e["result"] == "giveup"]
        self.assertEqual(len(giveups), 1)
        self.assertEqual(giveups[0]["error_kind"], "invalid_response")

    # ---- CR-M5-06：map 并发 + 默认 writer 落盘——每行可解析、seq 与行序一致 ----
    def test_concurrent_map_events_log_integrity(self):
        transport = FakeTransport()  # 全部 ok；map_workers=4 并发产 LLM 事件
        run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                     summarizer=_summarizer(transport, map_workers=4))
        log = self.out / "events.log"
        raw_lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
        events = read_events(log)
        self.assertEqual(len(events), len(raw_lines))  # 每行均可解析（无交错/截断）
        self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))  # seq 与行序一致
        llm = [e for e in events if e["event_type"] == "llm"]
        self.assertEqual(len([e for e in llm if e["kind"] == "map"]), 5)  # 5 片各 1 次 ok
        self.assertEqual(len([e for e in llm if e["kind"] == "reduce"]), 1)

    # ---- AR-M5-01：持久化 error 收敛——底层原文只进 giveup 事件 detail ----
    def test_persisted_error_excludes_raw_exception(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [TimeoutError(RAW_SENTINEL)])
        with self.assertRaises(RuntimeError) as ctx:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport, max_retries=1))
        self.assertNotIn(RAW_SENTINEL, str(ctx.exception))  # 抛出消息收敛
        run_manifest = json.loads((self.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run_manifest["status"], "failed")
        self.assertNotIn(RAW_SENTINEL, run_manifest["error"])  # 持久化 error 收敛
        giveups = [e for e in _llm_events(self.out) if e["result"] == "giveup"]
        self.assertEqual(len(giveups), 1)
        self.assertEqual(giveups[0]["error_kind"], "timeout")
        self.assertIn(RAW_SENTINEL, giveups[0]["detail"])  # 原文经事件 detail 透出

    # ---- v1.17：空内容可重试，耗尽后 giveup（error_kind=empty_content）----
    def test_empty_content_retryable_exhaustion(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [FakeResp(200, {"choices": [
            {"message": {"content": ""}, "finish_reason": "length"}]})])
        with self.assertRaises(RuntimeError) as ctx:
            run_pipeline(str(self.media), self.out, asr_backend=LongMockASR(),
                         summarizer=_summarizer(transport))
        self.assertIn("empty_content", str(ctx.exception))
        # 只断言片 1：并发 map 下其他片的 ok 事件属正常噪声（异常经池传播）
        llm1 = [e for e in _llm_events(self.out) if e["slice_index"] == 0]
        self.assertEqual([e["result"] for e in llm1], ["retry", "retry", "retry", "giveup"])
        self.assertTrue(all(e["error_kind"] == "empty_content" for e in llm1))
        self.assertEqual([e["wait_s"] for e in llm1[:3]], [1.0, 2.0, 4.0])  # 同 5xx 指数退避
        raw = (self.out / "events.log").read_text(encoding="utf-8")
        self.assertIn("max_tokens", raw)  # 调参建议经事件 detail 透出
        self.assertNotIn("sk-test1234", raw)  # 脱敏保持

class TestSummarizerLevel(unittest.TestCase):
    """summarizer 级用例（无需 ffmpeg）：429 / 默认值。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.work_dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def _segments() -> list[Segment]:
        return [Segment(i * 10.0, i * 10.0 + 8.0, f"第{i}句" + "内容" * 30) for i in range(10)]

    # ---- A3：429 Retry-After 秒数 / HTTP-date / 无头回退（DR-M5-05）----
    def test_429_retry_after_seconds(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [(429, {"Retry-After": "2"}, {}), "ok"])
        sleeps: list[float] = []
        _summarizer(transport, sleeps).summarize(self._segments(), self.work_dir)
        self.assertGreaterEqual(sleeps[0], 2.0)

    def test_429_retry_after_http_date(self):
        transport = FakeTransport()
        future = datetime.now(timezone.utc) + timedelta(seconds=3)
        transport.set_script("map", 1, [(429, {"Retry-After": format_datetime(future)}, {}), "ok"])
        sleeps: list[float] = []
        _summarizer(transport, sleeps).summarize(self._segments(), self.work_dir)
        self.assertGreater(sleeps[0], 1.0)  # 明显大于指数退避的 1s 档位
        self.assertLessEqual(sleeps[0], 60.0)  # 封顶

    def test_429_without_retry_after_falls_back_to_exponential(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [(429, {}, {}), (429, {}, {}), "ok"])
        sleeps: list[float] = []
        _summarizer(transport, sleeps).summarize(self._segments(), self.work_dir)
        self.assertEqual(sleeps[:2], [1.0, 2.0])  # 无头 → 指数退避

    def test_timeout_classified_and_retried(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [TimeoutError("The read operation timed out"), "ok"])
        sleeps: list[float] = []
        events: list[dict] = []
        summarizer = _summarizer(transport, sleeps, event_hook=events.append)
        summarizer.summarize(self._segments(), self.work_dir)
        llm = [e for e in events if e["kind"] == "map"]
        self.assertEqual(llm[0]["error_kind"], "timeout")
        self.assertEqual(llm[0]["result"], "retry")

    # ---- v1.17：空内容重试后恢复（Gate A 4a/4b 实证的自动化覆盖）----
    def test_empty_content_recovers_on_retry(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [FakeResp(200, {"choices": [
            {"message": {"content": ""}, "finish_reason": "length"}]}), "ok"])
        sleeps: list[float] = []
        events: list[dict] = []
        _summarizer(transport, sleeps, event_hook=events.append).summarize(
            self._segments(), self.work_dir)
        llm = [e for e in events if e["kind"] == "map"]
        self.assertEqual([e["result"] for e in llm], ["retry", "ok"])
        self.assertEqual(llm[0]["error_kind"], "empty_content")
        self.assertEqual(sleeps, [1.0])

    # ---- P2-01：connect/write/pool 固定 30s（不随 base 收缩/attempt 放大）----
    def test_httpx_timeout_semantics(self):
        from videosummary.summarize.openai_compat import _httpx_timeout

        t1 = _httpx_timeout(1.0)  # A2 phase3 场景：base=1 的 fail-fast
        self.assertEqual(t1.read, 1.0)
        for phase in (t1.connect, t1.write, t1.pool):
            self.assertEqual(phase, 30.0)  # 固定，不随 base 收缩
        t4 = _httpx_timeout(240.0)  # base=120 的第 4 次尝试（封顶后 read 窗口）
        self.assertEqual(t4.read, 240.0)
        self.assertEqual(t4.connect, 30.0)  # 不随 attempt 放大

    # ---- v1.18：读超时按 attempt 递增、封顶 2×base（DR-M5-P1-02）----
    def test_timeout_escalates_capped(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [TimeoutError("t")] * 4 + ["ok"])
        _summarizer(transport, max_retries=4).summarize(self._segments(), self.work_dir)
        # min(120×n, 240)：第 2 次起封顶 2×base
        self.assertEqual(transport.timeouts[:5], [120, 240, 240, 240, 240])  # 前缀：片 1 的 5 次尝试

    def test_timeout_cap_scales_with_base(self):
        transport = FakeTransport()
        transport.set_script("map", 1, [TimeoutError("t")] * 3 + ["ok"])
        _summarizer(transport, timeout_seconds=300).summarize(self._segments(), self.work_dir)
        self.assertEqual(transport.timeouts[:4], [300, 600, 600, 600])  # 前缀：片 1 的 4 次尝试（封顶随 base）

    # ---- A7：超时默认值 120s ----
    def test_default_timeout_120(self):
        self.assertEqual(LLMConfig().timeout_seconds, 120)
        self.assertEqual(load_config().llm.timeout_seconds, 120)  # testenv 指向不存在配置


if __name__ == "__main__":
    unittest.main()
