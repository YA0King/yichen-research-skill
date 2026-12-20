"""yt-dlp discovery and failure reasons. Offline: the filesystem checks and subprocess are mocked."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from yichen_research.providers.social_free import http_utils as http
from yichen_research.providers.social_free.discovery import PublicSourceError
from yichen_research.providers.social_free.video_sources import youtube_comments

BOT = ("ERROR: [youtube] FwOTs4UxQS4: Sign in to confirm you’re not a bot. Use --cookies-from-browser "
       "or --cookies for the authentication.")


class YtDlpDetection(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"PATH": "/bin:/usr/bin"}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        http._YTDLP_LAST.clear()

    def _trusted(self, *paths):
        allowed = {str(p) for p in paths}
        return patch.object(http, "trusted_tool_path", side_effect=lambda p, directory=False: str(p) in allowed)

    def test_tool_next_to_the_running_interpreter_is_found(self):
        tool = Path(sys.executable).parent / "yt-dlp"
        with patch.object(http, "resolve_binary", return_value=""), self._trusted(tool), \
                patch.object(http.os, "access", return_value=True):
            self.assertEqual(http.ytdlp_command(), [str(tool)])
            self.assertTrue(http.has_binary("yt-dlp"))
            self.assertEqual(http.ytdlp_location(), "当前 Python 所在目录")  # a category, never the path

    def test_active_virtualenv_is_found(self):
        tool = Path("/opt/fixture-venv/bin/yt-dlp")
        with patch.dict(os.environ, {"VIRTUAL_ENV": "/opt/fixture-venv"}), \
                patch.object(http, "resolve_binary", return_value=""), self._trusted(tool), \
                patch.object(http.os, "access", return_value=True):
            self.assertEqual(http.ytdlp_command(), [str(tool)])

    def test_module_in_the_running_interpreter_is_used_last(self):
        with patch.object(http, "resolve_binary", return_value=""), self._trusted(), \
                patch.object(http, "_interpreter_has_ytdlp", return_value=True):
            self.assertEqual(http.ytdlp_command(), [sys.executable, "-I", "-m", "yt_dlp"])
            self.assertEqual(http.ytdlp_location(), "当前 Python 的 yt_dlp 模块")

    def test_explicit_setting_never_falls_back(self):
        with patch.dict(os.environ, {"YICHEN_RESEARCH_YTDLP": "relative/yt-dlp"}), \
                patch.object(http, "resolve_binary", return_value="/usr/local/bin/yt-dlp") as resolve:
            self.assertEqual(http.ytdlp_command(), [])
            resolve.assert_not_called()
        with patch.dict(os.environ, {"YICHEN_RESEARCH_YTDLP": "/opt/tools/yt-dlp"}), \
                patch.object(http, "resolve_binary", side_effect=lambda v: v if v == "/opt/tools/yt-dlp" else ""):
            self.assertEqual(http.ytdlp_command(), ["/opt/tools/yt-dlp"])

    def test_runner_accepts_only_the_own_interpreter_module(self):
        with patch("subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "{}", "")
            http.default_cmd_runner([sys.executable, "-I", "-m", "yt_dlp", "--version"])
            self.assertEqual(run.call_args.args[0][:4], [sys.executable, "-I", "-m", "yt_dlp"])
            for argv in ([sys.executable, "-c", "pass"], [sys.executable, "-I", "-m", "pip"]):
                with self.subTest(argv=argv), patch.object(http, "resolve_binary", return_value=""):
                    with self.assertRaises(ValueError):
                        http.default_cmd_runner(argv)

    def test_missing_tool_is_reported_as_missing_not_as_private(self):
        with patch.object(http, "ytdlp_command", return_value=[]), \
                patch.object(http.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("8.8.8.8", 443))]):
            with self.assertRaises(PublicSourceError) as error:
                youtube_comments("FwOTs4UxQS4", 5, False, "popular", http.default_cmd_runner)
        self.assertEqual(error.exception.code, "yt_dlp_missing")
        self.assertIn("pip install yt-dlp", str(error.exception))

    def test_bot_check_survives_redaction_and_names_the_cause(self):
        with patch.object(http, "resolve_binary", return_value="/usr/local/bin/yt-dlp"), patch("subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 1, "", BOT)
            _, _, err = http.default_cmd_runner(["yt-dlp", "--version"])
        self.assertNotIn("cookies", err)
        self.assertEqual(http._ytdlp_reason(err), "bot_check")
        with self.assertRaises(PublicSourceError) as error:
            youtube_comments("FwOTs4UxQS4", 5, False, "popular", lambda argv, timeout: (1, "", err))
        self.assertEqual(error.exception.code, "public_login_required")
        self.assertIn("not a bot", str(error.exception))

    def test_success_clears_an_earlier_failure(self):
        http._YTDLP_LAST["reason"] = "bot_check"
        data = http.run_ytdlp_json("FwOTs4UxQS4", cmd_runner=lambda argv, timeout: (0, '{"id": "FwOTs4UxQS4"}', ""))
        self.assertEqual(data["id"], "FwOTs4UxQS4")
        self.assertEqual(http.ytdlp_failure()[0], "public_access_required")


if __name__ == "__main__":
    unittest.main()
