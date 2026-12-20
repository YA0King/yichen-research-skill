"""Offline unit tests for the proxy/retry improvements (stdlib unittest)."""
import http.client
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from yichen_research.providers.social_free import http_utils as hu


class ProxyHandlerForTest(unittest.TestCase):
    def test_loopback_and_private_are_direct(self):
        for url in ("http://localhost:8080/feed", "http://127.0.0.1/feed",
                    "http://192.168.1.5/feed", "http://[::1]/feed"):
            self.assertEqual(hu.proxy_handler_for(url).proxies, {}, url)

    def test_public_host_uses_environment(self):
        with mock.patch.dict(os.environ, {"https_proxy": "http://proxy.example:3128"}, clear=False):
            handler = hu.proxy_handler_for("https://www.bilibili.com/")
        self.assertIn("proxy.example", str(handler.proxies))


class _FakeResp:
    status = 200
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, n=-1):
        return b"ok"


class RetryTest(unittest.TestCase):
    def test_get_retries_once_on_incomplete_read(self):
        calls = {"n": 0}

        class Opener:
            def open(self, req, timeout=None):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise http.client.IncompleteRead(b"partial")
                return _FakeResp()

        with mock.patch.object(hu, "validate_public_url", side_effect=lambda u, **kw: u), \
             mock.patch("urllib.request.build_opener", return_value=Opener()), \
             mock.patch("yichen_research.providers.social_free.source_policy.check_hop", lambda *a: None):
            resp = hu.default_http_transport("GET", "https://www.bilibili.com/", {}, None, 5.0)
        self.assertEqual(resp.status, 200)
        self.assertEqual(calls["n"], 2)

    def test_post_is_not_retried(self):
        calls = {"n": 0}

        class Opener:
            def open(self, req, timeout=None):
                calls["n"] += 1
                raise http.client.IncompleteRead(b"partial")

        with mock.patch.object(hu, "validate_public_url", side_effect=lambda u, **kw: u), \
             mock.patch("urllib.request.build_opener", return_value=Opener()), \
             mock.patch("yichen_research.providers.social_free.source_policy.check_hop", lambda *a: None):
            with self.assertRaises(hu.PublicTransportError):
                hu.default_http_transport("POST", "https://www.bilibili.com/", {}, b"x", 5.0)
        self.assertEqual(calls["n"], 1)


if __name__ == "__main__":
    unittest.main()
