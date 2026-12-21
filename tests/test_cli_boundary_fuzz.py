"""Boundary fuzz regressions: malformed JSON / huge numbers / empty targets.

Evidence (2026-12-21 fuzz, 356 cases over all 23 subcommands): aggregate and
merge-gaps raised TypeError/AttributeError/OverflowError tracebacks, silently
dropped non-object items, accepted NaN/count mismatches, and plan shared
negative limits with the planner (rc=0 "unsupported").
"""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

COMMANDS = ["analyze-comments", "setup", "sources", "doctor", "providers",
            "matrix", "pricing", "status", "balance", "plan", "run-plan",
            "plan-status", "quote", "hot", "collection", "preview", "posts",
            "profiles", "comments", "search", "batch", "aggregate", "merge-gaps"]


def run_cli(*args, stdin=None):
    p = subprocess.run([sys.executable, "skills/yichen-research/scripts/run.py", *args], cwd=ROOT,
                       input=stdin, capture_output=True, text=True, timeout=30)
    assert "Traceback" not in p.stdout + p.stderr, p.stdout + p.stderr
    return p


def write(tmp, name, obj):
    path = pathlib.Path(tmp) / name
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj))
    return str(path)


def test_all_subcommands_help():
    assert len(COMMANDS) == 23
    for cmd in COMMANDS:
        p = run_cli(cmd, "--help")
        assert p.returncode == 0 and "usage:" in p.stdout, cmd


def test_aggregate_malformed_item_fields():
    base = {"platform": "youtube", "item_type": "post", "title": "t"}
    bad_items = [
        dict(base, metrics=123), dict(base, metrics=[1, 2]),
        dict(base, approx_metrics=123), dict(base, missing_fields=123),
        dict(base, missing_fields="abc"), dict(base, platform=["x"]),
        dict(base, author_handle={"x": 1}), "not-an-object", 42, None,
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for i, item in enumerate(bad_items):
            p = run_cli("aggregate", write(tmp, f"b{i}.json", {"items": [item]}))
            assert p.returncode == 2, (item, p.stdout)
            assert json.loads(p.stdout)["ok"] is False


def test_aggregate_count_mismatch_and_nan():
    with tempfile.TemporaryDirectory() as tmp:
        p = run_cli("aggregate", write(tmp, "c.json", {"items": [], "count": 999}))
        assert p.returncode == 2
        p = run_cli("aggregate", write(tmp, "n.json",
                                       '{"items":[{"metrics":{"likes":NaN}}]}'))
        assert p.returncode == 2
        p = run_cli("aggregate", write(tmp, "i.json",
                                       '{"items":[{"metrics":{"likes":Infinity}}]}'))
        assert p.returncode == 2


def test_aggregate_huge_metrics_no_overflow():
    item = {"platform": "youtube", "item_type": "post", "title": "t",
            "canonical_url": "https://youtube.com/watch?v=1",
            "metrics": {"views": 10**400, "likes": 1}}
    other = dict(item, canonical_url="https://youtube.com/watch?v=2",
                 metrics={"views": 3, "likes": 2})
    third = dict(item, canonical_url="https://youtube.com/watch?v=3",
                 metrics={"views": 4, "likes": 3})
    with tempfile.TemporaryDirectory() as tmp:
        p = run_cli("aggregate", write(tmp, "h.json", {"items": [item, other]}))
        assert p.returncode == 0, p.stdout + p.stderr
        p = run_cli("aggregate", write(tmp, "h3.json",
                                       {"items": [item, other, third]}))
        assert p.returncode == 0, p.stdout + p.stderr
        out = json.loads(p.stdout)
        assert out["median_views"] == 4
        assert 1e15 in [t["views_vs_median"] for t in out["top_items"]]


def test_aggregate_negative_and_huge_budget_args():
    with tempfile.TemporaryDirectory() as tmp:
        f = write(tmp, "ok.json", {"items": []})
        for opt in ("--token-budget", "--top-n"):
            assert run_cli("aggregate", f, opt, "-1").returncode == 2
            assert run_cli("aggregate", f, opt, "1.5").returncode == 2
            assert run_cli("aggregate", f, opt, "9" * 5000).returncode == 2


def test_merge_gaps_original_billing_not_object():
    plan = "g1.1." + "a" * 32
    free = {"action": "posts", "count": 0, "items": [],
            "follow_up": {"plan": plan}}
    with tempfile.TemporaryDirectory() as tmp:
        for i, billing in enumerate(["zz", [], 123]):
            supp = {"action": "posts", "count": 0, "items": [],
                    "batch_id": "b1", "billing": billing}
            orig = {"batch_id": "b1", "action": "posts"}
            p = run_cli("merge-gaps", write(tmp, "f.json", free),
                        write(tmp, f"s{i}.json", supp),
                        "--original-supplement", write(tmp, "o.json", orig))
            assert p.returncode == 2, p.stdout


def test_merge_gaps_bool_count_rejected():
    from yichen_research.gap_merge import merge_gaps
    doc = {"action": "posts", "count": True,
           "items": [{"platform": "youtube", "item_type": "post"}]}
    try:
        merge_gaps(doc, doc)
    except ValueError:
        pass
    else:
        raise AssertionError("bool count accepted")


def test_quote_empty_target_rejected_locally():
    p = run_cli("quote", "--action", "post", "--target", "   ")
    assert p.returncode == 2
    assert "empty" in json.loads(p.stdout)["error"]


def test_plan_numeric_validation_local():
    from yichen_research import task_plan
    from yichen_research.cli import build_parser

    class ExplodingClient:
        def plan(self, body, **kw):
            raise AssertionError("planner must not be called")

    bad = [["plan", "--query", "hi", "--comment-limit", "-5"],
           ["plan", "--query", "hi", "--comment-limit", "0"],
           ["plan", "--query", "hi", "--comment-limit", "1001"],
           ["plan", "--query", "hi", "--top-k", "0"],
           ["plan", "--query", "hi", "--top-k", "101"],
           ["plan", "--query", "hi", "--min-followers", "-1"],
           ["plan", "--query", "hi", "--min-followers", "100",
            "--max-followers", "5"],
           ["plan", "--target", ""],
           ["plan", "--query", "hi", "--budget-credits", "99999999999999999"]]
    for argv in bad:
        args = build_parser().parse_args(argv)
        try:
            task_plan.execute(ExplodingClient(), args)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {argv}")


def test_offline_boundary_rejects():
    # Negative/zero limits, bad tiers, malformed files: rc=2, no traceback.
    cases = [["--tier", "free", "hot", "youtube", "--limit", "0"],
             ["--tier", "free", "search", "--query", "youtube:hi",
              "--read-limit", "11"],
             ["--tier", "free", "search", "--query", "youtube:hi",
              "--cache-hours", "169"],
             ["batch", "x", "--offset", "-1"],
             ["matrix", "--ledger", "--fresh-days", "366"],
             ["setup", "nope123"], ["plan-status", "../etc"],
             ["aggregate", "/nonexistent/x.json"],
             ["merge-gaps", "/nonexistent/a.json", "/nonexistent/b.json"],
             ["analyze-comments", "/nonexistent/x.json"]]
    for argv in cases:
        assert run_cli(*argv).returncode == 2, argv


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all boundary tests passed")
