"""Paid posts must not lose their images when they carry no text."""
import unittest

from test_delivery_consistency import job, receipt
from yichen_research.providers.social_sba.adapter import SocialBatchProvider, _post_media_urls


class SbaMediaPreservationTests(unittest.TestCase):
    def test_image_list_dicts_become_image_urls(self):
        item = SocialBatchProvider._normalize_post_dict("xiaohongshu", {
            "id": "65f0", "url": "https://www.xiaohongshu.com/explore/65f0",
            "imageList": [{"urlDefault": "https://img.example/1.jpg"},
                          {"url": "https://img.example/2.jpg"},
                          {"urlDefault": "https://img.example/1.jpg"},
                          {"src": "ftp://img.example/3.jpg"}],
            "stats": {"likes": 3},
        })
        self.assertEqual(item.extra["image_urls"],
                         ["https://img.example/1.jpg", "https://img.example/2.jpg"])
        self.assertFalse(item.title or item.text)

    def test_text_posts_also_keep_media(self):
        item = SocialBatchProvider._normalize_post_dict("xiaohongshu", {
            "id": "65f0", "title": "有標題的圖文",
            "images": ["https://img.example/1.jpg"],
        })
        self.assertEqual(item.extra["image_urls"], ["https://img.example/1.jpg"])

    def test_media_url_collection_accepts_provider_spellings_and_deduplicates(self):
        rows = _post_media_urls({"media": [{"href": "https://img.example/a.jpg"}],
                                  "image_urls": ["https://img.example/b.jpg"] * 30})
        self.assertIn("https://img.example/a.jpg", rows)
        self.assertIn("https://img.example/b.jpg", rows)
        self.assertEqual(len(rows), 2)

    def test_complete_gallery_survives_public_batch(self):
        images = [f"https://mmbiz.qpic.cn/mmbiz_png/album/{i}" for i in range(24)]
        row = job("wechat_mp", 1, id="album", title="Photos", content_type="gallery",
                  images=images + images[:2])
        result = receipt("post", [row])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["items"][0]["extra"]["image_urls"], images)

    def test_only_images_are_usable(self):
        images = ["https://img.example/1.jpg"]
        row = job("xiaohongshu", 1, images=images)
        self.assertEqual(receipt("post", [row])["items"][0]["extra"]["image_urls"], images)

    def test_invalid_urls_and_video_do_not_count_as_images(self):
        rows = ["https://", "https://bad host/p.png", "https://u:p@example.org/1.png",
                "https://img.example/v.mp4?q=1", "https://[broken", "https://example.org:bad/a.jpg"]
        self.assertEqual(_post_media_urls({"images": rows}), [])
        media = [{"type": "video", "url": "https://img.example/preview.jpg"},
                 {"url": "https://img.example/mixed"}, {"mime_type": "video/mp4", "src": "https://img.example/p.png"}]
        self.assertEqual(_post_media_urls({"media": media}), [])
        self.assertFalse(receipt("post", [job("xiaohongshu", 1, media=media)])["items"])
        self.assertEqual(_post_media_urls({"media": [{"type": "photo", "url": "https://img.example/1"}]}),
                         ["https://img.example/1"])


if __name__ == "__main__":
    unittest.main()
