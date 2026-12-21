import json
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from yichen_research.core.normalize import clean_text, compute_hygiene_stats
from yichen_research.providers.social_free.adapter import SocialFreeProvider
from yichen_research.providers.social_free.http_utils import (
    HttpResponse, _run_bounded, extract_assigned_json, extract_data_sjs_blocks,
    extract_script_by_id, resolve_binary,
)


def test_extract_assigned_json_fast_and_legacy_paths():
    assert extract_assigned_json(
        'x window.__INITIAL_STATE__={"a":[1,{"b":"}x"}]};var y=1',
        "window.__INITIAL_STATE__=") == {"a": [1, {"b": "}x"}]}
    # JS literals still repaired via the legacy path.
    assert extract_assigned_json(
        'window.__INITIAL_STATE__={"a":undefined,"s":new Set([1,2]),"m":new Map()}',
        "window.__INITIAL_STATE__=") == {"a": None, "s": [1, 2], "m": []}
    assert extract_assigned_json("no marker {}", "window.__INITIAL_STATE__=") is None
    assert extract_assigned_json("window.__INITIAL_STATE__={bad", "window.__INITIAL_STATE__=") is None


def test_extract_script_helpers():
    assert extract_script_by_id('<script id="__NEXT_DATA__">{"x":1}</script>', "__NEXT_DATA__") == {"x": 1}
    assert extract_script_by_id('<script id="__NEXT_DATA__">{"x":1}</script>', "__NEXT_DATA__") == {"x": 1}
    assert extract_data_sjs_blocks(
        '<script type="application/json" data-sjs>{"x":2}</script>') == [{"x": 2}]


def test_http_response_memoises_text_and_json():
    resp = HttpResponse(200, "https://example.com", {}, b'{"a": 1}')
    assert resp.json() is resp.json()
    assert resp.text() is resp.text()
    resp.body = b'{"a": 2}'  # reassignment invalidates the memo
    assert resp.json() == {"a": 2}


def test_duplicate_get_deduped_but_post_and_failures_not():
    calls = []

    def fake(method, url, headers, body, timeout, follow_redirects=True):
        calls.append((method, url))
        status = 429 if "limited" in url else 200
        return HttpResponse(status, url, {}, b'{"code":0}')

    provider = SocialFreeProvider(transport=fake)
    for _ in range(3):
        assert provider.transport("GET", "https://www.zhihu.com/question/1", {}, None, 5).status == 200
    assert len(calls) == 1
    # Different headers are a different request.
    provider.transport("GET", "https://www.zhihu.com/question/1", {"User-Agent": "m"}, None, 5)
    assert len(calls) == 2
    # POSTs and non-200s are never memoised.
    for _ in range(2):
        provider.transport("POST", "https://www.zhihu.com/question/1", {}, b"{}", 5)
        provider.transport("GET", "https://www.zhihu.com/limited", {}, None, 5)
    assert len(calls) == 6
    # Replacing the transport clears the cache.
    provider.transport = fake
    provider.transport("GET", "https://www.zhihu.com/question/1", {}, None, 5)
    assert len(calls) == 7


def test_rate_limited_200_body_not_cached():
    calls = []

    def fake(method, url, headers, body, timeout, follow_redirects=True):
        calls.append(url)
        return HttpResponse(200, url, {}, b'{"code":-412}')

    provider = SocialFreeProvider(transport=fake)
    for _ in range(2):
        provider.transport("GET", "https://api.bilibili.com/x/web-interface/search/type", {}, None, 5)
    assert len(calls) == 2


def test_clean_text_control_chars():
    assert clean_text("a\x00\x07b\tc\nd\x85e  f") == "ab\tc\nde f"
    assert clean_text("hello") == "hello"


def test_hygiene_stats_unchanged():
    payload = {"x": "y" * 100, "z": "中文"}
    stats = compute_hygiene_stats(payload, [])
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    assert stats["raw_bytes"] == len(raw.encode("utf-8"))
    assert stats["raw_tokens_est"] == max(1, (len(raw) + 3) // 4)
    assert stats["cleaned_bytes"] == 2


def test_run_bounded_caps_stdout_and_truncates_stderr():
    env = dict(os.environ)
    rc, out, err = _run_bounded(
        [sys.executable, "-c", "import sys; sys.stdout.write('x'*100); sys.stderr.write('e'*100)"],
        env=env, timeout=10, max_stdout=1000, max_stderr=10)
    assert rc == 0 and out == "x" * 100 and err == "e" * 10
    try:
        _run_bounded([sys.executable, "-c", "import sys; sys.stdout.write('x'*100000)"],
                     env=env, timeout=10, max_stdout=1000, max_stderr=10)
        raise AssertionError("expected OSError")
    except OSError:
        pass


def test_resolve_binary_repeatable():
    assert resolve_binary("python3") == resolve_binary("python3")
    assert resolve_binary("definitely-not-a-real-tool-xyz") == ""


def test_cli_json_input_bounded():
    from yichen_research import cli
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "in.json"
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"items": []}).encode())  # BOM still ok
        assert cli._read_json_file(str(path)) == {"items": []}
        original = cli._MAX_JSON_INPUT_BYTES
        cli._MAX_JSON_INPUT_BYTES = 4
        try:
            cli._read_json_file(str(path))
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        finally:
            cli._MAX_JSON_INPUT_BYTES = original


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
    print("all ok")
