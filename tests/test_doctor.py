"""M3 环境自检/自愈自动化验收（docs/DESIGN.md v1.10 §6.3A，八条断言）。

注入缝（全程禁止 monkeypatch，与 M2 同一纪律）：
- locate_tool / doctor 的 env、cache_bin、old_bin、locate、probe、config、
  downloader 均为构造参数；CLI 层经 click CliRunner 的 env 隔离
  （PATH/USERPROFILE/VIDEOSUMMARY_CACHE 指向临时目录）。
- --fix 用 fake downloader（不做真实下载；真实下载验收在 §6.3B 场景②）。
"""

import hashlib
import io
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import testenv  # noqa: F401 隔离真实 LLM 配置（须先于 videosummary 导入）

try:
    from typer.testing import CliRunner
except ImportError:  # 托管 Python 无 typer 时 CLI 用例跳过（包依赖见 pyproject）
    CliRunner = None

from videosummary import doctor as doctor_mod
from videosummary.config import Config, LLMConfig
from videosummary.deps import ToolFixError, fix_tools, locate_tool
from videosummary.models import ChunkResult, Segment
from videosummary.pipeline import run_pipeline

FFMPEG = locate_tool("ffmpeg")
FFPROBE = locate_tool("ffprobe")

REPO_ROOT = Path(__file__).resolve().parents[1]


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


# ---- A-1：locate_tool 检测顺序（§7.1，DR-M3-05）----
class TestLocateToolOrder(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.env_dir = _touch(tmp / "envdir" / "ffmpeg.exe")
        self.path_dir = _touch(tmp / "pathdir" / "ffmpeg.exe")
        self.cache_bin = tmp / "cache" / "bin"
        self.old_bin = tmp / "old" / "bin"
        self.cache_hit = _touch(self.cache_bin / "ffmpeg.exe")
        self.old_hit = _touch(self.old_bin / "ffmpeg.exe")

    def tearDown(self):
        self._tmp.cleanup()

    def _locate(self, env):
        return locate_tool(
            "ffmpeg", env=env, cache_bin=self.cache_bin, old_bin=self.old_bin
        )

    def test_order_env_path_cache_old(self):
        # ① 工具环境变量优先
        env = {"VIDEOSUMMARY_FFMPEG": str(self.env_dir), "PATH": str(self.path_dir.parent)}
        self.assertEqual(self._locate(env), str(self.env_dir))
        # ② PATH 次之
        env = {"PATH": str(self.path_dir.parent)}
        self.assertEqual(Path(self._locate(env)).parent, self.path_dir.parent)
        # ③ 便携缓存（PATH 指向空目录，确保命中的是缓存级而非 PATH 级）
        empty_path = Path(self._tmp.name) / "empty-path"
        empty_path.mkdir()
        env = {"PATH": str(empty_path)}
        self.assertEqual(self._locate(env), str(self.cache_hit))
        # ④ 旧 skill 缓存
        cache_miss = Path(self._tmp.name) / "empty" / "bin"
        env = {"PATH": str(empty_path)}
        found = locate_tool("ffmpeg", env=env, cache_bin=cache_miss, old_bin=self.old_bin)
        self.assertEqual(found, str(self.old_hit))
        # 全部缺失 → None
        self.assertIsNone(
            locate_tool("ffmpeg", env={"PATH": str(cache_miss)}, cache_bin=cache_miss, old_bin=cache_miss)
        )

    def test_env_var_empty_or_invalid_is_unset(self):
        # 空串视为未设置 → 落回 PATH
        env = {"VIDEOSUMMARY_FFMPEG": "", "PATH": str(self.path_dir.parent)}
        self.assertEqual(Path(self._locate(env)).parent, self.path_dir.parent)
        # 指向不存在路径同样视为未设置
        env = {"VIDEOSUMMARY_FFMPEG": str(Path(self._tmp.name) / "nope.exe"),
               "PATH": str(self.path_dir.parent)}
        self.assertEqual(Path(self._locate(env)).parent, self.path_dir.parent)


# ---- A-2/A-3/A-8：doctor 报告、退出码、解释器口径、LLM 非阻断 ----
class TestDoctorReport(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name) / "home"
        # 伪造具备 funasr 的候选 venv（仅路径存在，probe 注入模拟探测结果）
        self.venv_py = _touch(
            self.home / ".cache" / "videosummary" / "venv" / "Scripts" / "python.exe"
        )
        self.fake_current = Path(self._tmp.name) / "elsewhere" / "python.exe"

    def tearDown(self):
        self._tmp.cleanup()

    def _doctor(self, **kwargs):
        lines: list[str] = []
        kwargs.setdefault("current_has", False)  # 默认模拟「当前解释器无 funasr」
        code = doctor_mod.doctor(
            env={"PATH": ""},
            home=self.home,
            current=self.fake_current,
            on_event=lines.append,
            **kwargs,
        )
        return code, "\n".join(lines)

    def test_all_ready_exit0_and_no_api_key(self):
        cfg = Config(llm=LLMConfig(base_url="https://x.invalid", api_key="sk-testsecret999", model="m1"))
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: True,  # 候选 venv 具备 funasr
            config=cfg,
        )
        self.assertEqual(code, 0)
        self.assertIn("[OK] ffmpeg", out)
        self.assertIn("已配置（model: m1）", out)
        self.assertNotIn("sk-testsecret999", out)  # 密钥不出现在任何输出
        self.assertIn(f"选定解释器: {self.venv_py}", out)  # 报告选定解释器

    def test_missing_tool_exit2_with_hint(self):
        code, out = self._doctor(
            locate=lambda name: None if name == "ffmpeg" else f"/fake/bin/{name}",
            probe=lambda p: True,
            config=Config(),
        )
        self.assertEqual(code, 2)
        self.assertIn("[缺失] ffmpeg", out)
        self.assertIn("v2s doctor --fix", out)  # 修复建议

    def test_python_selected_interpreter_version_checked(self):
        """CR-M3-04：选定解释器版本过低 → python 项缺失、exit 2，并报告两个版本。"""
        # 选定解释器（候选 venv）Python 3.9 → python 项缺失
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: True,
            version_probe=lambda p: (3, 9, 6),
            config=Config(),
        )
        self.assertEqual(code, 2)
        self.assertIn("[缺失] python", out)
        self.assertIn("3.9.6", out)
        self.assertIn(str(self.venv_py), out)
        # 选定解释器达标 → python 项 OK，detail 同时报告两个解释器
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: True,
            version_probe=lambda p: (3, 11, 9),
            config=Config(),
        )
        self.assertEqual(code, 0)
        self.assertIn("[OK] python", out)
        self.assertIn("3.11.9", out)

    def test_funasr_interpreter_semantics(self):
        # 正向：当前解释器无 funasr、候选 venv 有 → OK + 重启命令提示
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: "venv" in str(p),
            config=Config(),
        )
        self.assertEqual(code, 0)
        self.assertIn("[OK] funasr/torch", out)
        self.assertIn("重启命令", out)
        # 反向：候选 venv 也无 → 缺失 + venv 引导命令，exit 2
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: False,
            config=Config(),
        )
        self.assertEqual(code, 2)
        self.assertIn("[缺失] funasr/torch", out)
        self.assertIn("pip install funasr torch", out)
        # 当前解释器本身具备 → 直接 OK，不触发候选探测
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: self.fail("当前解释器具备时不应探测候选"),
            config=Config(),
            current_has=True,
        )
        self.assertEqual(code, 0)
        self.assertIn("当前解释器可用", out)

    def test_llm_unconfigured_non_blocking(self):
        # A-8：其余全就绪 + LLM 未配置 → exit 0，标注可选（DR-M3-09）
        code, out = self._doctor(
            locate=lambda name: f"/fake/bin/{name}",
            probe=lambda p: True,
            config=Config(),  # LLM 三要素全空
        )
        self.assertEqual(code, 0)
        self.assertIn("未配置（可选", out)
        self.assertNotIn("缺失项", out)

    def test_fix_failure_exit2_with_guidance(self):
        """--fix 下载失败（离线/校验失败）：报告原因与手动指引，exit 2（§4.5）。"""
        import os

        def failing_downloader(url: str, dest: Path) -> None:
            raise OSError("simulated offline")

        old_cache = os.environ.get("VIDEOSUMMARY_CACHE")
        os.environ["VIDEOSUMMARY_CACHE"] = str(Path(self._tmp.name) / "fix-cache")
        try:
            code, out = self._doctor(
                fix=True,
                locate=lambda name: None if name == "ffmpeg" else f"/fake/bin/{name}",
                probe=lambda p: True,
                config=Config(),
                downloader=failing_downloader,
            )
        finally:
            if old_cache is None:
                os.environ.pop("VIDEOSUMMARY_CACHE", None)
            else:
                os.environ["VIDEOSUMMARY_CACHE"] = old_cache
        self.assertEqual(code, 2)
        self.assertIn("修复失败", out)
        self.assertIn("手动下载", out)


# ---- A-4：模板包数据可读且与仓库根回退副本一致 ----
class TestPromptsPackageData(unittest.TestCase):
    def test_package_prompts_readable_and_match_repo_fallback(self):
        from importlib.resources import files

        prompts = files("videosummary") / "prompts"
        for name in ("map.md.j2", "reduce.md.j2"):
            packaged = (prompts / name).read_text(encoding="utf-8")
            fallback = (REPO_ROOT / "prompts" / name).read_text(encoding="utf-8")
            self.assertEqual(packaged, fallback, f"{name} 包内与仓库根不一致")


# ---- A-6：--fix 流程（fake downloader 三用例，DR-M3-02/06）----
class TestFixTools(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dest_bin = Path(self._tmp.name) / "bin"
        # 制品 A：zip（ffmpeg/ffprobe 同一归档）；制品 B：裸二进制（yt-dlp）
        self.zip_bytes = self._make_zip("pkg/bin/ffmpeg.exe", b"ffmpeg-binary")
        self.raw_bytes = b"ytdlp-binary"
        self.manifest = {
            "windows-amd64": {
                "ffmpeg": {
                    "url": "https://fake.invalid/ffmpeg.zip",
                    "version": "9.0.2",
                    "sha256": hashlib.sha256(self.zip_bytes).hexdigest(),
                    "size": len(self.zip_bytes),
                    "archive_member": "pkg/bin/ffmpeg.exe",
                },
                "yt-dlp": {
                    "url": "https://fake.invalid/yt-dlp",
                    "version": "2026.10.26",
                    "sha256": hashlib.sha256(self.raw_bytes).hexdigest(),
                    "size": len(self.raw_bytes),
                },
            }
        }
        self.downloads: list[str] = []

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def _make_zip(member: str, content: bytes) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(member, content)
        return buf.getvalue()

    def _fake_downloader(self, payloads: dict[str, bytes]):
        def download(url: str, dest: Path) -> None:
            self.downloads.append(url)
            dest.write_bytes(payloads[url])

        return download

    def _fix(self, missing, **overrides):
        kwargs = dict(
            dest_bin=self.dest_bin,
            platform="windows-amd64",  # 触发 .exe 后缀分支
            manifest=self.manifest,
            downloader=self._fake_downloader(overrides.pop("payloads")),
            on_event=lambda msg: None,
        )
        return fix_tools(missing, **kwargs)

    def test_success_install(self):
        payloads = {
            "https://fake.invalid/ffmpeg.zip": self.zip_bytes,
            "https://fake.invalid/yt-dlp": self.raw_bytes,
        }
        fixed = self._fix(["ffmpeg", "yt-dlp"], payloads=payloads)
        self.assertEqual(fixed, ["ffmpeg", "yt-dlp"])
        self.assertEqual((self.dest_bin / "ffmpeg.exe").read_bytes(), b"ffmpeg-binary")
        self.assertEqual((self.dest_bin / "yt-dlp.exe").read_bytes(), b"ytdlp-binary")
        self.assertEqual(list(self.dest_bin.glob("*.tmp")), [])  # 无临时文件残留

    def test_sha256_mismatch_cleans_up_and_keeps_existing(self):
        _touch(self.dest_bin / "yt-dlp.exe")  # 已有可用工具
        (self.dest_bin / "yt-dlp.exe").write_bytes(b"original")
        bad_zip = self._make_zip("pkg/bin/ffmpeg.exe", b"tampered")
        payloads = {"https://fake.invalid/ffmpeg.zip": bad_zip}
        with self.assertRaises(ToolFixError):
            self._fix(["ffmpeg", "yt-dlp"], payloads=payloads)
        self.assertFalse((self.dest_bin / "ffmpeg.exe").exists())  # 失败不留产物
        self.assertEqual((self.dest_bin / "yt-dlp.exe").read_bytes(), b"original")  # 不覆盖
        self.assertEqual(list(self.dest_bin.glob("*.tmp")), [])  # 临时文件已清理

    def test_posix_chmod_executable(self):
        """CR-M3-02：POSIX 平台落盘前对暂存文件补 0o755 可执行位。

        Windows 的 stat 无 exec 位，无法断言文件模式；用 recording fake
        断言 chmod_fn 以 0o755 被调用，并验证无 .exe 后缀分支。
        """
        manifest = {
            "macos-amd64": {
                "yt-dlp": {
                    "url": "https://fake.invalid/yt-dlp",
                    "version": "2026.10.26",
                    "sha256": hashlib.sha256(self.raw_bytes).hexdigest(),
                    "size": len(self.raw_bytes),
                },
            }
        }
        chmod_calls: list[tuple[str, int]] = []
        fixed = fix_tools(
            ["yt-dlp"],
            dest_bin=self.dest_bin,
            platform="macos-amd64",
            manifest=manifest,
            downloader=self._fake_downloader(
                {"https://fake.invalid/yt-dlp": self.raw_bytes}
            ),
            chmod_fn=lambda p, mode: chmod_calls.append((str(p), mode)),
            on_event=lambda msg: None,
        )
        self.assertEqual(fixed, ["yt-dlp"])
        target = self.dest_bin / "yt-dlp"  # POSIX 无 .exe 后缀
        self.assertTrue(target.is_file())
        self.assertEqual(chmod_calls, [(str(target) + ".tmp", 0o755)])

    def test_idempotent_skip_existing(self):
        payloads = {
            "https://fake.invalid/ffmpeg.zip": self.zip_bytes,
            "https://fake.invalid/yt-dlp": self.raw_bytes,
        }
        self._fix(["ffmpeg", "yt-dlp"], payloads=payloads)
        calls = len(self.downloads)
        fixed = self._fix(["ffmpeg", "yt-dlp"], payloads=payloads)  # 已就绪项跳过
        self.assertEqual(fixed, [])
        self.assertEqual(len(self.downloads), calls)  # 无重复下载


# ---- A-5：启动自检按阶段集（DR-M3-04）----
class TinyASR:
    """全缓存复用的 mock ASR：all_cached=True → transcribing 不进阶段集。"""

    def transcribe(self, chunks, asr_dir, *, language=None, hotwords=None):
        return [
            ChunkResult(
                text="你好世界",
                segments=[Segment(p.trust_start - p.window_start,
                                  p.trust_end - p.window_start, "你好世界")],
            )
            for p, _ in chunks
        ]

    def all_cached(self, chunks, asr_dir, *, language=None, hotwords=None) -> bool:
        return True


SIX_SECTION_MD = "## 概览\n有。\n\n## 要点\n- 有\n\n## 脉络\n[00:00:01] 有。\n\n## 细节\n有。\n\n## 观点\n无\n\n## 行动\n无\n"


class TinySummarizer:
    is_configured = True

    def __init__(self):
        self.calls = 0

    def summary_valid(self, work_dir, segments) -> bool:
        return (Path(work_dir) / "summary.md").exists()

    def summarize(self, segments, work_dir, *, title=None):
        self.calls += 1
        (Path(work_dir) / "summary.md").write_text(SIX_SECTION_MD, encoding="utf-8")


@unittest.skipUnless(FFMPEG and FFPROBE, "需要 ffmpeg/ffprobe 可用")
class TestStartupPreflight(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.media = tmp / "fixture.wav"
        subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(self.media)],
            check=True,
        )
        self.out = tmp / "out"

    def tearDown(self):
        self._tmp.cleanup()

    def test_summary_only_skips_ffmpeg_and_funasr(self):
        """纯补摘要/全缓存复用：ffmpeg 缺失也不阻断（DR-M3-04）。"""
        summarizer = TinySummarizer()
        run_pipeline(str(self.media), self.out, asr_backend=TinyASR(), summarizer=summarizer)
        self.assertTrue((self.out / "summary.md").exists())
        (self.out / "summary.md").unlink()  # 制造「纯补摘要」场景
        # ffmpeg/ffprobe 报缺失（ffprobe 探测用真实后端完成，工具判定走注入 locator）
        deny_ffmpeg = lambda name: None if name in ("ffmpeg", "ffprobe") else locate_tool(name)
        run_pipeline(
            str(self.media), self.out,
            asr_backend=TinyASR(), summarizer=summarizer, tool_locator=deny_ffmpeg,
        )
        self.assertEqual(summarizer.calls, 2)  # 成功进入摘要
        self.assertTrue((self.out / "summary.md").exists())

    @unittest.skipUnless(CliRunner, "需要 typer（pip install . 或 PYTHONPATH=src + typer）")
    def test_missing_ffmpeg_fail_fast_no_artifacts(self):
        """缺 ffmpeg 且需转写：fail fast、退出码 2、任务目录无产物。"""
        from videosummary.cli import app

        runner = CliRunner()
        empty_home = Path(self._tmp.name) / "empty-home"
        (empty_home / "path").mkdir(parents=True)
        result = runner.invoke(
            app,
            ["run", str(self.media), "-o", str(self.out)],
            env={
                "PATH": str(empty_home / "path"),  # PATH 无工具
                "USERPROFILE": str(empty_home),    # 便携缓存/旧 venv 均落空
                "HOME": str(empty_home),
                "VIDEOSUMMARY_CACHE": str(empty_home / "cache"),
            },
        )
        self.assertEqual(result.exit_code, 2, result.output)
        self.assertIn("ffmpeg", result.output)
        self.assertFalse((self.out / "job.json").exists())  # 未创建任务产物


# ---- A-7：CLI smoke ----
@unittest.skipUnless(CliRunner, "需要 typer（pip install . 或 PYTHONPATH=src + typer）")
class TestCliSmoke(unittest.TestCase):
    def test_help_commands(self):
        from videosummary.cli import app

        runner = CliRunner()
        for args in (["run", "--help"], ["resume", "--help"], ["doctor", "--help"]):
            result = runner.invoke(app, args)
            self.assertEqual(result.exit_code, 0, f"{args}: {result.output}")


if __name__ == "__main__":
    unittest.main()
