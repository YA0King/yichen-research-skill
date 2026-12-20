"""Independent review of 0.17.0 proxy support: the proxy shown is the proxy used, credentials never cross
in clear text, variables read like the standard library, and a disabled source still never auto-charges."""
import os
import unittest
from unittest.mock import patch

from yichen_research.providers.social_free import http_utils as http
from yichen_research.providers.social_free.source_policy import _PLATFORM_ANSWERS
from yichen_research.providers.social_tiered.router import _NO_AUTO_CHARGE

CLEAN = {k: v for k, v in os.environ.items() if k.lower() not in ("https_proxy", "http_proxy", "no_proxy",
                                                                   "yichen_research_proxy", "request_method")}


def env(**values):
    return patch.dict(os.environ, {**CLEAN, **values}, clear=True)


class ProxyAddress(unittest.TestCase):
    def test_https_proxy_urls_are_refused(self):
        with env(HTTPS_PROXY="https://user:secret@proxy.example:443"):
            self.assertIsNone(http._proxy_address("https://user:secret@proxy.example:443"))
            status = http.proxy_status()
            self.assertFalse(status["active"])
            self.assertIn("HTTPS_PROXY", status["unsupported"])
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {})
            self.assertIn("http://", http.proxy_hint())
            self.assertNotIn("secret", repr(status) + http.proxy_hint())

    def test_the_proxy_shown_is_the_proxy_used(self):
        for value in ("http://proxy.example:3128#@evil.example:80", "http://proxy.example:3128/path",
                      "http://proxy.example:3128?x=1", "http://proxy example:3128", "socks5://proxy.example:1080"):
            with self.subTest(value=value):
                self.assertIsNone(http._proxy_address(value))
        self.assertEqual(http._proxy_address("http://u:p%40ss@Proxy.Example:3128/"), "http://u:p%40ss@proxy.example:3128")
        self.assertEqual(http._proxy_address("proxy.example:8080"), "http://proxy.example:8080")
        self.assertEqual(http._proxy_address("http://[::1]:7897"), "http://[::1]:7897")
        self.assertIsNone(http._proxy_address("http://proxy.example:0"))
        for value, shown in (("http://u:secret@proxy.example:3128", "http://proxy.example:3128"),
                             ("http://proxy.example:3128", "http://proxy.example:3128"),
                             ("http://u:secret@[::1]:7897", "http://[::1]:7897")):
            with self.subTest(value=value), env(HTTPS_PROXY=value):
                status = http.proxy_status()
                self.assertTrue(status["active"])
                self.assertEqual(status["proxies"], {"https": shown})
                self.assertNotIn("secret", repr(status) + http.proxy_hint())


class ProxyVariables(unittest.TestCase):
    def test_only_the_urls_own_scheme_is_proxied(self):
        with env(HTTP_PROXY="http://proxy.example:3128"):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {})
            self.assertEqual(http._proxies_for("http://www.bilibili.com/"), {"http": "http://proxy.example:3128"})
        with env(HTTPS_PROXY="http://proxy.example:3128"):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {"https": "http://proxy.example:3128"})

    def test_lowercase_wins_and_empty_lowercase_cancels(self):
        with env(HTTPS_PROXY="http://upper.example:1", https_proxy="http://lower.example:2"):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {"https": "http://lower.example:2"})
        with env(HTTPS_PROXY="http://upper.example:1", https_proxy=""):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {})

    def test_cgi_ignores_uppercase_http_proxy(self):
        with env(REQUEST_METHOD="GET", HTTP_PROXY="http://evil.example:1"):
            self.assertEqual(http._proxies_for("http://www.bilibili.com/"), {})
        with env(REQUEST_METHOD="GET", http_proxy="http://ok.example:2"):
            self.assertEqual(http._proxies_for("http://www.bilibili.com/"), {"http": "http://ok.example:2"})

    def test_lan_and_no_proxy_hosts_stay_direct(self):
        with env(HTTP_PROXY="http://proxy.example:3128", NO_PROXY="feeds.example.org"):
            for url in ("http://nas:4000/feed", "http://router.lan/rss", "http://box.home.arpa/x", "http://127.0.0.1:8080",
                        "http://10.0.0.2/feed", "http://localhost:4000", "http://feeds.example.org/rss"):
                with self.subTest(url=url):
                    self.assertEqual(http._proxies_for(url), {})

    def test_switch_off_is_direct(self):
        with env(HTTPS_PROXY="http://proxy.example:3128", YICHEN_RESEARCH_PROXY="off"):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {})


class RunPlanSkipsNotes(unittest.TestCase):
    def test_run_plan_recheck_never_fetches_prices(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from yichen_research.cli import main
        from yichen_research.providers.social_sba.client import SocialBatchClient
        calls = []

        def fake(method, path, **kwargs):
            calls.append(path)
            if path == "/v1/plan":
                return 200, {"status": "ready", "goal": "search_accounts", "platform": "douyin", "plan_id": "f" * 64,
                             "effective_limit": 5, "steps": [{"kind": "search_accounts", "search_type": "accounts",
                                                              "billing_unit_items": 20, "max_credits": 60}]}
            return 200, {"status": "queued"}
        args = ["--tier", "sba", "run-plan", "--goal", "search_accounts", "--platform", "douyin", "--query", "coffee",
                "--limit", "5", "--plan-id", "f" * 64, "--request-id", "test-run-1", "--max-credits", "60", "--confirm"]
        with patch.dict(os.environ, {"SOCIALBATCH_API_KEY": "sk_test_fixture"}), \
                patch.object(SocialBatchClient, "_request", side_effect=fake), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(args), 0)
        self.assertIn("/v1/plan/run", calls)
        self.assertNotIn("/v1/pricing", calls)


class DisabledSourceNeverCharges(unittest.TestCase):
    def test_kept_platform_answers_never_auto_charge(self):
        self.assertLessEqual(set(_PLATFORM_ANSWERS), set(_NO_AUTO_CHARGE))


if __name__ == "__main__":
    unittest.main()
