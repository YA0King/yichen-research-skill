"""analyze-comments must read the tool's own comments output. Synthetic fixtures only."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from yichen_research.cli import main
from yichen_research.comment_evidence import analyze_files

TIKTOK = "https://www.tiktok.com/@fixture/video/7106594312292453670"


def _free_tiktok(count=5):
    """Shape of `comments --tier free` (ResearchEnvelope.to_public_dict)."""
    return {"status": "completed", "action": "comments", "count": count, "items": [
        {"platform": "tiktok", "item_type": "comment", "canonical_url": TIKTOK, "source_tier": "free",
         "item_id": str(7006741818104726299 + n), "text": f"fixture comment {n}", "author_name": "A",
         "author_handle": f"user{n}", "published_at": "2021-09-11T18:17:13+00:00",
         "metrics": {"likes": n, "comments": 0}, "extra": {"public_source": "direct"}}
        for n in range(count)],
        "product_delivery": {}, "input_delivery": []}


class CommentEnvelopeInput(unittest.TestCase):
    def _write(self, folder, name, data):
        path = Path(folder) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def test_free_comments_json_is_accepted_by_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "free.json", _free_tiktok())
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["analyze-comments", path])
            report = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual((report["records"], report["unique_comments"]), (5, 5))
        self.assertEqual(report["platforms"], {"tiktok": 5})
        self.assertEqual(report["posts"][0]["post_url"], TIKTOK)
        self.assertEqual(report["evidence"][0]["comment_id"], "7006741818104726299")

    def test_paid_and_free_outputs_merge_on_the_same_comment_id(self):
        paid = _free_tiktok(3)
        for item in paid["items"]:
            item["source_tier"] = "sba"
            item.pop("extra")
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze_files([self._write(tmp, "a.json", _free_tiktok()), self._write(tmp, "b.json", paid)])
        self.assertEqual((report["records"], report["unique_comments"], report["duplicate_rows"]), (8, 5, 3))

    def test_free_reddit_comments_stay_non_commercial(self):
        data = {"status": "completed", "items": [
            {"platform": "reddit", "item_type": "comment", "source_tier": "free", "item_id": "kxyz123",
             "canonical_url": "https://www.reddit.com/r/AI_Agents/comments/1abcde/title/kxyz123/",
             "text": "fixture", "extra": {"public_source": "direct"}}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "r.json", data)
            report = analyze_files([path])
            self.assertTrue(report["evidence"][0]["non_commercial_only"])
            self.assertEqual(report["posts"][0]["post_url"], "https://www.reddit.com/comments/1abcde/")
            with self.assertRaises(ValueError):
                analyze_files([path], commercial=True)

    def test_comment_links_and_bare_ids_resolve_to_the_post(self):
        data = {"items": [
            {"platform": "youtube", "item_type": "comment", "item_id": "Ugz1",
             "canonical_url": "https://www.youtube.com/watch?v=FwOTs4UxQS4&lc=Ugz1", "text": "a"},
            {"platform": "bilibili", "item_type": "comment", "item_id": "123", "canonical_url": "BV1T9xp8EFZA",
             "text": "b"},
            {"platform": "bilibili", "item_type": "post", "canonical_url": "BV1T9xp8EFZA", "title": "not a comment"}]}
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze_files([self._write(tmp, "m.json", data)])
        self.assertEqual(report["records"], 2)
        self.assertEqual(sorted(p["post_url"] for p in report["posts"]),
                         ["https://www.bilibili.com/video/BV1T9xp8EFZA", "https://www.youtube.com/watch?v=FwOTs4UxQS4"])

    def test_wrong_json_explains_what_to_pass(self):
        cases = ({"status": "completed", "items": [{"platform": "tiktok", "item_type": "post", "canonical_url": TIKTOK}]},
                 {"ok": False, "error": "fixture"}, {"anything": 1})
        with tempfile.TemporaryDirectory() as tmp:
            for n, data in enumerate(cases):
                with self.subTest(n=n), self.assertRaisesRegex(ValueError, "comments"):
                    analyze_files([self._write(tmp, f"{n}.json", data)])

    def test_failed_items_and_sensitive_text_are_still_filtered(self):
        data = _free_tiktok(2)
        data["items"][1]["text"] = "token=fixture-secret"
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze_files([self._write(tmp, "s.json", data)])
        self.assertEqual(report["unique_comments"], 1)
        self.assertEqual(report["excluded"], {"sensitive_text": 1})
        self.assertNotIn("fixture-secret", json.dumps(report))


if __name__ == "__main__":
    unittest.main()
