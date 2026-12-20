import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest.mock import patch
from yichen_research.cli import main
from yichen_research.providers.social_sba.client import SocialBatchClient


class TaskPlan(unittest.TestCase):
    def test_guard(self):
        with patch.object(SocialBatchClient, "_request", return_value=(200, {})) as send, redirect_stdout(StringIO()):
            for target in ("wechat_mp:gh_example", "youtube:@Example", "x:example"):
                self.assertEqual(main(["--tier","sba","profiles",target,"--max-credits","900"]),2)
            args = ["quote","--action","profile","--target","wechat_mp:gh_example","--intent","只拿标题"]
            self.assertEqual(main(["--tier","free",*args]),2)
            self.assertEqual(main([*args,"--no-posts"]),2)
            send.assert_not_called()
            self.assertEqual(main(args),0)
            send.assert_called_once_with("POST","/v1/plan",json_body={"targets":["wechat_mp:gh_example"],"intent":"只拿标题"})

    def test_quote_scope(self):
        from yichen_research.core.interface import QuoteResult
        result = QuoteResult(provider_id="social_sba", action="profile", total_items=1, valid_items=1,
                             invalid_items=0, items=[dict(valid=True, effective_limit=30, billing_unit_items=30,
                                                        reserved_pages=1, target="untrusted")],
                             raw={"planning": dict(scope="profile_and_posts", directory_credits=260,
                                                   directory_max=30, message="untrusted")}).to_public_dict()
        self.assertEqual(result["planning"]["directory_credits"], 260)
        self.assertEqual(result["billing_terms"][0]["effective_limit"], 30)
        self.assertNotIn("untrusted", str(result))

    def test_contract(self):
        task = ["--target", "wechat_mp:gh_example", "--intent", "标题", "--choice", "titles"]
        paid = ["run-plan", *task, "--plan-id", "a"*64, "--request-id", "test-1234", "--max-credits", "260"]
        with patch.object(SocialBatchClient, "_request", return_value=(200, {})) as send, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(["--tier", "free", "plan", *task]), 2)
            self.assertEqual(main([*paid, "--confirm"]), 2)
            self.assertEqual(main(["plan-status", "plan_../x"]), 2)
            with self.assertRaises(SystemExit):
                main(["--tier", "sba", *paid])
            self.assertEqual(main(["--tier", "sba", *paid[:-1], "0", "--confirm"]), 2)
            send.assert_not_called()
            self.assertEqual(main(["plan", *task]), 0)
            send.assert_called_once_with("POST", "/v1/plan", json_body={"targets":[task[1]], "intent":"标题", "choice":"titles"})
            self.assertEqual(main(["--tier", "sba", *paid, "--confirm"]), 0)
            self.assertEqual(send.call_args.args[1], "/v1/plan/run")
            self.assertTrue(send.call_args.kwargs["require_auth"])
            self.assertEqual(send.call_args.kwargs["json_body"]["max_credits"], 260)
            first = send.call_args
            self.assertEqual(main(["--tier", "sba", *paid, "--confirm"]), 0)
            self.assertEqual(send.call_args, first)
            self.assertEqual(main(["plan-status", "plan_example"]), 0)
            send.assert_called_with("GET", "/v1/plan/runs/plan_example", require_auth=True)

    def test_same_budget_and_reuse_quote(self):
        import json
        result = {"status": "ready", "reserved_credits": 120, "reuse_cap_credits": 0}
        options = ["--intent", "标题", "--target", "x:example", "--budget-credits", "120",
                   "--fit-budget", "--check-reuse", "--choice", "titles"]
        with patch.object(SocialBatchClient, "_request", return_value=(200, result)) as send:
            for command in (["plan"], ["quote", "--action", "profile"]):
                with redirect_stdout(StringIO()) as out:
                    self.assertEqual(main(["--tier", "sba", *command, *options]), 0)
                self.assertEqual(json.loads(out.getvalue()), result)
                send.assert_called_once_with("POST", "/v1/plan", require_auth=True, json_body={
                    "intent": "标题", "targets": ["x:example"], "budget_credits": 120,
                    "fit_budget": True, "choice": "titles"})
                send.reset_mock()

    def test_no_budget_bypass_or_unrequested_auth(self):
        with patch.object(SocialBatchClient, "_request") as send, redirect_stdout(StringIO()):
            for args in (["quote", "--action", "profile", "--budget-credits", "1"],
                         ["quote", "--action", "profile", "--limit", "5", "--budget-credits", "1"],
                         ["plan", "--budget-credits", "0"], ["plan", "--check-reuse"],
                         ["--tier", "sba", "run-plan", "--budget-credits", "1", "--max-credits", "2",
                          "--confirm", "--plan-id", "a"*64, "--request-id", "test-1234"]):
                self.assertEqual(main([*args, "--target", "x:example"]), 2)
            send.assert_not_called()

    def test_zero_reuse_is_explicit_and_never_escalates(self):
        args = ["--tier", "sba", "run-plan", "--target", "x:example", "--check-reuse",
                "--max-credits", "0", "--confirm", "--plan-id", "b"*64, "--request-id", "test-0000"]
        with patch.object(SocialBatchClient, "_request", return_value=(200, {})) as send, redirect_stdout(StringIO()):
            self.assertEqual(main(args), 0)
            send.assert_called_once_with("POST", "/v1/plan/run", require_auth=True, json_body={
                "targets": ["x:example"], "plan_id": "b"*64, "request_id": "test-0000", "max_credits": 0})

    def test_product_matrix_distinguishes_unknown_paused_and_unsupported(self):
        from yichen_research.providers.social_free.catalog import paid_availability
        matrix = paid_availability({"platforms": [
            {"platform": "youtube", "actions": ["profile", "post"], "paused_actions": ["post"]}
        ]})
        products = matrix["youtube"]["paid_products"]
        self.assertEqual(products["account_posts"], "available")
        self.assertEqual(products["transcript"], "paused")
        self.assertEqual(products["search_posts"], "unknown")
        self.assertEqual(products["search_accounts"], "unknown")
        self.assertEqual(products["collection"], "unknown")
        self.assertEqual(products["trending"], "unavailable")
        self.assertEqual(matrix["linkedin"]["paid_products"]["search_accounts"], "unavailable")
        self.assertEqual(matrix["x"]["paid_products"]["profile"], "unknown")

    def test_offline_product_states_and_markdown(self):
        import json
        with patch.object(SocialBatchClient, "status") as status:
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["matrix"]), 0)
            rows = json.loads(out.getvalue())["platforms"]
            self.assertEqual(len(rows), 16)
            for platform, row in rows.items():
                unavailable = set()
                if platform in {"linkedin", "wechat_channels"}:
                    unavailable.add("search_accounts")
                if platform not in {"youtube", "tiktok", "douyin", "wechat_channels"}:
                    unavailable.add("collection")
                if platform in {"instagram", "youtube", "facebook", "linkedin", "wechat", "wechat_channels"}:
                    unavailable.add("trending")
                for key, state in row["paid_products"].items():
                    self.assertEqual(state, "unavailable" if key in unavailable else "unknown", (platform, key))
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["matrix", "--format", "markdown"]), 0)
            self.assertIn("Paid (catalog only)", out.getvalue().splitlines()[2])
            self.assertIn("Catalog only", out.getvalue().splitlines()[-1])
            self.assertIn("matrix --live", out.getvalue().splitlines()[-1])
            status.assert_not_called()
            status.return_value = {"platforms": [{"platform": "youtube", "actions": ["profile"]}]}
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["matrix", "--live", "--format", "markdown"]), 0)
            self.assertIn("Paid (live)", out.getvalue())
            self.assertNotIn("catalog only", out.getvalue().lower())


class PlannerVocabulary(unittest.TestCase):
    """Reviewer case 2026-12-20: `plan --goal search_posts` read as 'post search unsupported' on all 16 platforms."""

    PRICES = {"platforms": [
        {"platform": "xiaohongshu", "search_unit_items": 20, "search_max_items": 20},
        {"platform": "bilibili", "search_unit_items": 20, "search_max_items": 40},
        {"platform": "weibo", "search_unit_items": 22, "search_max_items": 33},
        {"platform": "douyin", "account_search_unit_items": 20, "account_search_max_items": 20},
        {"platform": "instagram", "account_search_unit_items": 20, "account_search_max_items": 50},
    ]}

    def run_cli(self, args, plan=None, prices=None, code=0):
        import json
        calls = []

        def fake(method, path, **kwargs):
            calls.append((method, path, kwargs))
            if path == "/v1/pricing":
                if isinstance(prices, Exception):
                    raise prices
                return 200, prices if prices is not None else self.PRICES
            return 200, plan if plan is not None else {"status": "ready", "steps": [{"kind": "search"}]}

        with patch.object(SocialBatchClient, "_request", side_effect=fake), \
                redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            self.assertEqual(main(args), code)
        return json.loads(out.getvalue()), calls

    def test_product_ids_are_sent_as_planner_goals(self):
        for goal, sent, extra in (("search_posts", "search", ["--platform", "xiaohongshu", "--query", "coffee"]),
                                  ("account_posts", "posts", ["--target", "x:example"]),
                                  ("post", "content", ["--target", "x:example"]),
                                  ("search", "search", ["--platform", "xiaohongshu", "--query", "coffee"])):
            with self.subTest(goal=goal):
                _, calls = self.run_cli(["plan", "--goal", goal, *extra])
                self.assertEqual(calls[0][:2], ("POST", "/v1/plan"))
                self.assertEqual(calls[0][2]["json_body"]["goal"], sent)
        _, calls = self.run_cli(["plan", "--target", "x:example", "--choice", "account_posts"])
        self.assertEqual(calls[0][2]["json_body"]["choice"], "posts")

    def test_unknown_goal_is_rejected_before_sharing(self):
        for option in ("--goal", "--choice"):
            with self.subTest(option=option):
                data, calls = self.run_cli(["plan", option, "search_postz", "--platform", "xiaohongshu",
                                            "--query", "coffee"], code=2)
                self.assertEqual(calls, [])
                self.assertIn("search_posts", data["error"])
                self.assertIn("请求未发送", data["error"])

    def test_run_plan_sends_the_same_planner_goal(self):
        run = ["--tier", "sba", "run-plan", "--goal", "search_posts", "--platform", "xiaohongshu",
               "--query", "coffee", "--plan-id", "c" * 64, "--request-id", "test-5678",
               "--max-credits", "465", "--confirm"]
        _, calls = self.run_cli(run, plan={"status": "queued"})
        self.assertEqual(calls[-1][1], "/v1/plan/run")
        self.assertEqual(calls[-1][2]["json_body"]["goal"], "search")

    def test_refusal_keeps_reason_and_cannot_run(self):
        reason = ("Account search is not available for LinkedIn yet. Use search_type='posts' for keyword "
                  "search there. You were not charged.")
        refusal = {"status": "unsupported", "summary": reason, "warnings": [reason], "steps": [],
                   "alternatives": [], "reserved_credits": 0}
        args = ["--goal", "search_accounts", "--platform", "linkedin", "--query", "coffee"]
        data, _ = self.run_cli(["plan", *args], plan=refusal)
        self.assertEqual((data["status"], data["summary"]), ("unsupported", reason))
        self.assertNotIn("服务端未确认", str(data))
        _, calls = self.run_cli(["--tier", "sba", "run-plan", *args, "--plan-id", "d" * 64,
                                 "--request-id", "test-9012", "--max-credits", "100", "--confirm"],
                                plan=refusal, code=2)
        self.assertNotIn("/v1/plan/run", [c[1] for c in calls])
        # A server that claims "ready" for a different product still stops.
        wrong = {"status": "ready", "goal": "search", "steps": [{"kind": "search"}], "plan_id": "e" * 64}
        data, _ = self.run_cli(["plan", *args], plan=wrong, code=2)
        self.assertIn("服务端未确认", data["error"])

    def test_page_billing_note(self):
        def ready(platform, wanted, **step):
            return {"status": "ready", "platform": platform, "effective_limit": wanted, "reserved_credits": 465,
                    "steps": [dict({"kind": "search", "max_credits": 465}, **step)]}
        base = ["plan", "--goal", "search_posts", "--query", "coffee", "--platform"]
        data, _ = self.run_cli([*base, "xiaohongshu", "--limit", "5"], plan=ready("xiaohongshu", 5))
        self.assertEqual(data["page_billing"]["same_price_up_to"], 20)
        self.assertEqual(data["page_billing"]["pages"], 1)
        self.assertIn("465 积分", data["page_billing"]["note"])
        self.assertEqual(data["reserved_credits"], 465)
        data, _ = self.run_cli([*base, "bilibili", "--limit", "30"], plan=ready("bilibili", 30))
        self.assertEqual((data["page_billing"]["pages"], data["page_billing"]["same_price_up_to"]), (2, 40))
        data, _ = self.run_cli([*base, "weibo", "--limit", "30"], plan=ready("weibo", 30))
        self.assertEqual(data["page_billing"]["same_price_up_to"], 33)  # never beyond the platform maximum
        for platform, wanted in (("xiaohongshu", 20), ("bilibili", 40)):
            data, _ = self.run_cli([*base, platform], plan=ready(platform, wanted))
            self.assertNotIn("page_billing", data)
        from yichen_research.providers.social_sba.client import SocialBatchError
        data, _ = self.run_cli([*base, "xiaohongshu"], plan=ready("xiaohongshu", 5),
                               prices=SocialBatchError("offline"))
        self.assertEqual(data["status"], "ready")
        self.assertNotIn("page_billing", data)
        # List steps carry their own page size; the platform maximum still bounds the suggestion.
        def accounts(platform, wanted):
            return {"status": "ready", "goal": "search_accounts", "platform": platform, "effective_limit": wanted,
                    "steps": [{"kind": "search_accounts", "search_type": "accounts", "billing_unit_items": 20,
                               "max_credits": 60}]}
        args = ["plan", "--goal", "search_accounts", "--query", "coffee", "--platform"]
        data, _ = self.run_cli([*args, "douyin", "--limit", "5"], plan=accounts("douyin", 5))
        self.assertEqual(data["page_billing"]["same_price_up_to"], 20)
        self.assertIn("60 积分", data["page_billing"]["note"])
        data, _ = self.run_cli([*args, "instagram", "--limit", "45"], plan=accounts("instagram", 45))
        self.assertEqual(data["page_billing"]["same_price_up_to"], 50)  # never the 60 of three pages
        data, _ = self.run_cli([*args, "instagram", "--limit", "45"], plan=accounts("instagram", 45),
                               prices=SocialBatchError("offline"))
        self.assertNotIn("page_billing", data)  # two or more pages need the maximum

    def test_posts_goal_with_keyword_points_to_post_search(self):
        refusal = {"status": "unsupported", "summary": "请指定搜索后所需的内容。", "steps": []}
        data, _ = self.run_cli(["plan", "--goal", "posts", "--platform", "xiaohongshu", "--query", "coffee"],
                               plan=refusal)
        self.assertIn("--goal search_posts", data["hint"])
        data, _ = self.run_cli(["plan", "--goal", "posts", "--target", "x:example"], plan=refusal)
        self.assertNotIn("hint", data)


class RawQuotePageBilling(unittest.TestCase):
    def quote(self, **row):
        from yichen_research.core.interface import QuoteResult
        return QuoteResult(provider_id="social_sba", action="search", total_items=1, valid_items=1, invalid_items=0,
                           items=[dict(valid=True, **row)], raw={"search_type": "posts"}).to_public_dict()

    def test_partial_single_page_is_explained(self):
        out = self.quote(effective_limit=5, billing_unit_items=20, reserved_pages=1)
        self.assertEqual(out["billing_terms"][0]["same_price_up_to"], 20)
        self.assertIn("不加价", out["page_billing_note"])
        for row in (dict(effective_limit=20, billing_unit_items=20, reserved_pages=1),
                    dict(effective_limit=30, billing_unit_items=20, reserved_pages=2),
                    dict(effective_limit=5, reserved_pages=1)):
            with self.subTest(row=row):
                out = self.quote(**row)
                self.assertNotIn("same_price_up_to", out["billing_terms"][0])
                self.assertNotIn("page_billing_note", out)


class WholePageDelivery(unittest.TestCase):
    """Services that deliver the whole paid page report delivers_up_to; older ones do not."""

    def test_plan_reports_whole_page_without_price_lookup(self):
        plan = {"status": "ready", "platform": "xiaohongshu", "effective_limit": 5, "reserved_credits": 465,
                "steps": [{"kind": "search", "max_credits": 465, "billing_unit_items": 20, "delivers_up_to": 20}]}
        data, calls = PlannerVocabulary.run_cli(self, ["plan", "--goal", "search_posts", "--platform", "xiaohongshu",
                                                       "--query", "coffee", "--limit", "5"], plan=plan)
        self.assertEqual(data["page_billing"]["delivers_up_to"], 20)
        self.assertNotIn("same_price_up_to", data["page_billing"])
        self.assertIn("会交付整页", data["page_billing"]["note"])
        self.assertNotIn("--limit", data["page_billing"]["note"])
        self.assertNotIn("/v1/pricing", [c[1] for c in calls])
        plan["effective_limit"] = 20
        data, _ = PlannerVocabulary.run_cli(self, ["plan", "--goal", "search_posts", "--platform", "xiaohongshu",
                                                   "--query", "coffee"], plan=plan)
        self.assertNotIn("page_billing", data)

    def test_raw_quote_prefers_delivers_up_to(self):
        quote = RawQuotePageBilling.quote
        out = quote(self, effective_limit=5, billing_unit_items=20, reserved_pages=1, delivers_up_to=20)
        self.assertEqual(out["billing_terms"][0]["delivers_up_to"], 20)
        self.assertNotIn("same_price_up_to", out["billing_terms"][0])
        self.assertIn("delivers_up_to", out["page_billing_note"])
        out = quote(self, effective_limit=20, billing_unit_items=20, reserved_pages=1, delivers_up_to=20)
        self.assertNotIn("delivers_up_to", out["billing_terms"][0])
        self.assertNotIn("page_billing_note", out)
