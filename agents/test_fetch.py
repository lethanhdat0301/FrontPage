"""Test cho fetch.py. Chạy: python -m unittest discover agents"""
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch  # noqa: E402

LONG = "Cloudflare ghi nhận số cuộc gọi ứng cứu tăng mạnh trong tháng này. " * 12
URL = "https://93.184.216.34/bai"


class ExtractTest(unittest.TestCase):
    def test_keeps_article_drops_menu_and_script(self):
        page = """<html><head><title>T</title><style>p{}</style></head><body><nav><ul><li>Trang chủ</li></ul></nav>
        <article><h1>Tiêu đề</h1><p>Đoạn <b>một</b> &amp; hai.</p><script>var p="<p>x</p>"</script></article>
        <footer><p>Bản quyền</p></footer></body></html>"""
        self.assertEqual(fetch.extract_text(page), "Tiêu đề\nĐoạn một & hai.")

    def test_unclosed_paragraphs_keep_following_text(self):
        self.assertEqual(fetch.extract_text("<p>Một<p>Hai"), "Một\nHai")

    def test_text_nested_in_list_and_quote_appears_once(self):
        self.assertEqual(fetch.extract_text("<blockquote><p>Câu nói</p></blockquote><ul><li><p>Ý</p></li></ul>"), "Câu nói\nÝ")

    def test_stray_closing_tag_does_not_unhide_or_hide(self):
        self.assertEqual(fetch.extract_text("</nav><p>Một</p><nav><p>ẩn</p></nav></nav><p>Hai</p>"), "Một\nHai")

    def test_plain_div_text_is_used_when_page_has_no_paragraphs(self):
        self.assertEqual(fetch.extract_text("<body><div>Chỉ có <i>div</i></div><nav>menu</nav></body>"), "Chỉ có div")


class FulltextTest(unittest.TestCase):
    def test_good_page(self):
        out = fetch.fetch_fulltext(URL, download=lambda url: f"<p>{LONG}</p>")
        self.assertEqual((out["fulltext_status"], out["error"]), ("ok", None))
        self.assertIn("Cloudflare", out["fulltext"])

    def test_short_page_is_failure_not_fulltext(self):
        out = fetch.fetch_fulltext(URL, download=lambda url: "<p>Vui lòng đăng nhập để đọc tiếp</p>")
        self.assertEqual((out["fulltext_status"], out["fulltext"]), ("failed", ""))
        self.assertIn("30 ký tự", out["error"])

    def test_download_error_is_recorded_not_raised(self):
        def broken(url):
            raise urllib.error.URLError("hết giờ")
        out = fetch.fetch_fulltext(URL, download=broken)
        self.assertEqual(out["fulltext_status"], "failed")
        self.assertIn("hết giờ", out["error"])

    def test_long_text_is_cut_at_20000(self):
        out = fetch.fetch_fulltext(URL, download=lambda url: f"<p>{'chữ ' * 9000}</p>")
        self.assertEqual(len(out["fulltext"]), 20_000)


class UrlTest(unittest.TestCase):
    def test_private_and_odd_urls_rejected(self):
        for url in ("file:///c:/x", "ftp://93.184.216.34/x", "http://localhost/x", "http://127.0.0.1", "http://10.0.0.5",
                    "http://[::1]/", "http://169.254.169.254/latest", "http://intranet/x", "javascript:alert(1)", ""):
            with self.subTest(url):
                self.assertFalse(fetch.is_public_url(url))

    def test_public_address_accepted(self):
        self.assertTrue(fetch.is_public_url(URL))

    def test_private_url_is_never_downloaded(self):
        calls = []
        out = fetch.fetch_fulltext("http://10.0.0.5/x", download=calls.append)
        self.assertEqual((out["fulltext_status"], calls), ("failed", []))


if __name__ == "__main__":
    unittest.main()
