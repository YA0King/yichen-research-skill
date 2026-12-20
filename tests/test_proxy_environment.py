"""Explicit proxy variables on proxy-only hosts. Offline: urllib and DNS are mocked; values are fixtures."""
import io
import os
import unittest
from unittest.mock import patch
from urllib.request import ProxyHandler

from yichen_research.providers.social_free import http_utils as http

PUBLIC_DNS = [(0, 0, 0, "", ("8.8.8.8", 443))]


def _ok():
    resp = io.BytesIO(b"ok")
    resp.status, resp.headers = 200, {}
    return resp


class ProxyEnvironment(unittest.TestCase):
    def _run(self, env, url="https://www.bilibili.com/x", dns=PUBLIC_DNS):
        with patch.dict(os.environ, dict({"PATH": "/bin:/usr/bin"}, **env), clear=True), \
                patch.object(http.socket, "getaddrinfo", side_effect=dns if isinstance(dns, Exception) else None,
                             return_value=None if isinstance(dns, Exception) else dns), \
                patch("urllib.request.build_opener") as build:
            build.return_value.open.return_value = _ok()
            result = http.default_http_transport("GET", url, {}, None, 1)
            handler = next(h for h in build.call_args.args if isinstance(h, ProxyHandler))
            return result, handler.proxies

    def test_https_proxy_variable_is_used_by_default(self):
        result, proxies = self._run({"HTTPS_PROXY": "http://127.0.0.1:7897"})
        self.assertEqual(result.status, 200)
        self.assertEqual(proxies, {"https": "http://127.0.0.1:7897"})

    def test_switch_off_keeps_the_old_direct_behaviour(self):
        _, proxies = self._run({"HTTPS_PROXY": "http://127.0.0.1:7897", "YICHEN_RESEARCH_PROXY": "off"})
        self.assertEqual(proxies, {})

    def test_no_proxy_and_local_hosts_stay_direct(self):
        _, proxies = self._run({"HTTPS_PROXY": "http://127.0.0.1:7897", "NO_PROXY": "bilibili.com"})
        self.assertEqual(proxies, {})
        self.assertEqual(http._proxies_for("http://127.0.0.1:1200/feed"), {})

    def test_without_variables_nothing_changes(self):
        _, proxies = self._run({})
        self.assertEqual(proxies, {})
        self.assertFalse(http.proxy_status()["active"])

    def test_os_proxy_settings_are_never_read(self):
        with patch.dict(os.environ, {"PATH": "/bin"}, clear=True), \
                patch("urllib.request.getproxies", return_value={"https": "http://system.invalid:8080"}):
            self.assertEqual(http._proxies_for("https://www.bilibili.com/"), {})

    def test_allowlist_and_policy_still_run_before_the_proxy(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:7897"}, clear=True), \
                patch("urllib.request.build_opener") as build:
            for url in ("https://evil.example.com/", "https://10.0.0.1/", "https://localhost/"):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    http.default_http_transport("GET", url, {}, None, 1)
            build.return_value.open.assert_not_called()

    def test_private_resolution_is_still_blocked_behind_a_proxy(self):
        with self.assertRaisesRegex(ValueError, "non-public DNS"):
            self._run({"HTTPS_PROXY": "http://127.0.0.1:7897"}, dns=[(0, 0, 0, "", ("10.1.2.3", 443))])

    def test_local_dns_failure_is_left_to_the_proxy(self):
        result, proxies = self._run({"HTTPS_PROXY": "http://127.0.0.1:7897"}, dns=OSError("no resolver"))
        self.assertEqual((result.status, bool(proxies)), (200, True))
        with self.assertRaises(http.PublicTransportError):
            self._run({}, dns=OSError("no resolver"))

    def test_socks_and_malformed_values_are_reported_not_used(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "socks5://127.0.0.1:1080"}, clear=True):
            status = http.proxy_status()
            self.assertFalse(status["active"])
            self.assertEqual(status["unsupported"], ["HTTPS_PROXY"])
            self.assertIn("http://", http.proxy_hint())

    def test_status_and_errors_never_show_proxy_credentials(self):
        env = {"HTTPS_PROXY": "http://user:fixture-secret@proxy.invalid:3128"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(http.proxy_status()["proxies"], {"https": "http://proxy.invalid:3128"})
            self.assertNotIn("fixture-secret", http.proxy_hint())
        with patch.dict(os.environ, env, clear=True), patch.object(http.socket, "getaddrinfo", return_value=PUBLIC_DNS), \
                patch("urllib.request.build_opener") as build:
            build.return_value.open.side_effect = OSError("refused")
            with self.assertRaises(http.PublicTransportError) as error:
                http.default_http_transport("GET", "https://www.bilibili.com/", {}, None, 1)
        self.assertIn("proxy.invalid:3128", str(error.exception))
        self.assertNotIn("fixture-secret", str(error.exception))

    def test_switch_off_with_variables_explains_the_failure(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:7897", "YICHEN_RESEARCH_PROXY": "off"}, clear=True):
            self.assertIn("YICHEN_RESEARCH_PROXY=off", http.proxy_hint())


if __name__ == "__main__":
    unittest.main()
