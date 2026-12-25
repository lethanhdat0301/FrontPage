"""Test cho images.py. Chạy: python -m unittest discover collector"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import images  # noqa: E402

PAGE = "https://bao.example/tin/bai-1.html"


def page(*metas: str) -> str:
    return "<html><head><title>Bài</title>" + "".join(metas) + "</head><body><p>Nội dung</p></body></html>"


class FindImageTest(unittest.TestCase):
    def test_reads_og_image(self):
        html = page('<meta property="og:image" content="https://cdn.example/a.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/a.jpg")

    def test_attribute_order_and_quotes_do_not_matter(self):
        html = page("<meta content='https://cdn.example/a.jpg' property='og:image' />")
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/a.jpg")

    def test_falls_back_to_twitter_image(self):
        html = page('<meta name="twitter:image" content="https://cdn.example/t.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/t.jpg")

    def test_og_image_wins_over_twitter_image(self):
        html = page('<meta name="twitter:image" content="https://cdn.example/t.jpg">',
                    '<meta property="og:image" content="https://cdn.example/a.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/a.jpg")

    def test_relative_and_protocol_relative_urls_are_resolved(self):
        self.assertEqual(images.find_image(page('<meta property="og:image" content="/anh/a.jpg">'), PAGE),
                         "https://bao.example/anh/a.jpg")
        self.assertEqual(images.find_image(page('<meta property="og:image" content="//cdn.example/a.jpg">'), PAGE),
                         "https://cdn.example/a.jpg")

    def test_http_is_upgraded_to_https(self):
        html = page('<meta property="og:image" content="http://cdn.example/a.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/a.jpg")

    def test_html_entities_in_the_url_are_decoded(self):
        html = page('<meta property="og:image" content="https://cdn.example/a.jpg?w=1200&amp;h=630">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/a.jpg?w=1200&h=630")

    def test_logos_icons_and_placeholders_are_rejected(self):
        for url in ("https://cdn.example/logo.png", "https://cdn.example/img/site-logo-1200.jpg",
                    "https://cdn.example/a.svg", "https://cdn.example/favicon.ico",
                    "https://cdn.example/default-share.png", "https://cdn.example/placeholder.jpg",
                    "data:image/png;base64,AAAA", "javascript:alert(1)", ""):
            html = page(f'<meta property="og:image" content="{url}">')
            self.assertIsNone(images.find_image(html, PAGE), url)

    def test_words_that_only_contain_logo_or_default_are_still_photos(self):
        for url in ("https://cdn.example/analogous-chip.jpg", "https://i.ytimg.com/vi/abc/maxresdefault.jpg",
                    "https://cdn.example/blanket-ban.jpg"):
            html = page(f'<meta property="og:image" content="{url}">')
            self.assertEqual(images.find_image(html, PAGE), url, url)

    def test_a_rejected_og_image_falls_back_to_the_twitter_image(self):
        html = page('<meta property="og:image" content="https://cdn.example/site-logo.png">',
                    '<meta name="twitter:image" content="https://cdn.example/bai.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example/bai.jpg")

    def test_http_image_on_an_explicit_port_cannot_be_upgraded_so_it_is_rejected(self):
        html = page('<meta property="og:image" content="http://cdn.example:8080/a.jpg">')
        self.assertIsNone(images.find_image(html, PAGE))
        html = page('<meta property="og:image" content="https://cdn.example:8443/a.jpg">')
        self.assertEqual(images.find_image(html, PAGE), "https://cdn.example:8443/a.jpg")

    def test_small_declared_width_is_rejected(self):
        html = page('<meta property="og:image" content="https://cdn.example/a.jpg">',
                    '<meta property="og:image:width" content="200">')
        self.assertIsNone(images.find_image(html, PAGE))
        big = html.replace('"200"', '"1200"')
        self.assertEqual(images.find_image(big, PAGE), "https://cdn.example/a.jpg")

    def test_page_without_image_or_broken_html_gives_none(self):
        self.assertIsNone(images.find_image(page(), PAGE))
        self.assertIsNone(images.find_image("<html><head><meta property='og:image'", PAGE))
        self.assertIsNone(images.find_image("", PAGE))

    def test_meta_tags_in_the_body_are_ignored(self):
        html = "<html><head></head><body><meta property='og:image' content='https://x.example/ad.jpg'></body></html>"
        self.assertIsNone(images.find_image(html, PAGE))


def collect(issue, **options):
    """Chạy collect_images mà không tra DNS: các tên miền .example trong test không có thật."""
    options.setdefault("is_public", lambda url: True)
    return images.collect_images(issue, **options)


def story(story_id, *links):
    return {"id": story_id, "links": [{"source": source, "title": "T", "url": url} for source, url in links]}


class CollectImagesTest(unittest.TestCase):
    def test_takes_the_first_article_that_has_an_image(self):
        pages = {"https://a.example/1": page(),
                 "https://b.example/1": page('<meta property="og:image" content="https://b.example/anh.jpg">'),
                 "https://c.example/1": page('<meta property="og:image" content="https://c.example/anh.jpg">')}
        issue = {"stories": [story(7, ("Báo A", "https://a.example/1"), ("Báo B", "https://b.example/1"),
                                   ("Báo C", "https://c.example/1"))]}
        found = collect(issue, download=pages.__getitem__)
        self.assertEqual(found, {"7": {"url": "https://b.example/anh.jpg", "source": "Báo B", "page": "https://b.example/1"}})

    def test_a_failed_download_moves_on_to_the_next_article(self):
        def download(url):
            if "a.example" in url:
                raise OSError("hết giờ")
            return page('<meta property="og:image" content="https://b.example/anh.jpg">')
        issue = {"stories": [story(1, ("Báo A", "https://a.example/1"), ("Báo B", "https://b.example/1"))]}
        self.assertEqual(collect(issue, download=download)["1"]["source"], "Báo B")

    def test_story_without_any_image_is_left_out(self):
        issue = {"stories": [story(1, ("Báo A", "https://a.example/1"))]}
        self.assertEqual(collect(issue, download=lambda url: page()), {})

    def test_gives_up_after_a_few_articles(self):
        opened = []
        def download(url):
            opened.append(url)
            return page()
        links = [(f"Báo {n}", f"https://bao{n}.example/1") for n in range(9)]
        collect({"stories": [story(1, *links)]}, download=download, tries=4)
        self.assertEqual(len(opened), 4)

    def test_unreadable_sites_and_non_web_links_are_skipped_without_using_up_tries(self):
        opened = []
        def download(url):
            opened.append(url)
            return page('<meta property="og:image" content="https://ok.example/anh.jpg">')
        issue = {"stories": [story(1, ("Bloomberg", "https://www.bloomberg.com/news/x"), ("Lạ", "ftp://x.example/1"),
                                   ("Báo OK", "https://ok.example/1"))]}
        found = collect(issue, download=download, unreadable=["bloomberg.com"], tries=1)
        self.assertEqual(opened, ["https://ok.example/1"])
        self.assertEqual(found["1"]["source"], "Báo OK")

    def test_any_error_on_one_page_does_not_stop_the_run(self):
        def download(url):
            if "a.example" in url:
                raise EOFError("dữ liệu nén bị cắt")
            return page('<meta property="og:image" content="https://b.example/anh.jpg">')
        issue = {"stories": [story(1, ("Báo A", "https://a.example/1"), ("Báo B", "https://b.example/1"))]}
        self.assertEqual(collect(issue, download=download)["1"]["source"], "Báo B")

    def test_a_link_that_is_not_a_valid_address_is_skipped(self):
        pages = {"https://b.example/1": page('<meta property="og:image" content="https://b.example/anh.jpg">')}
        issue = {"stories": [story(1, ("Hỏng", "http://[bad/x"), ("Báo B", "https://b.example/1"))]}
        self.assertEqual(collect(issue, download=pages.__getitem__)["1"]["source"], "Báo B")

    def test_links_into_a_private_network_are_never_opened(self):
        opened = []
        def download(url):
            opened.append(url)
            return page('<meta property="og:image" content="https://ok.example/anh.jpg">')
        issue = {"stories": [story(1, ("Nội bộ", "http://192.168.1.10/bai"), ("Máy này", "http://localhost:8080/bai"),
                                   ("Báo OK", "https://ok.example/1"))]}
        found = images.collect_images(issue, download=download, tries=1,
                                      is_public=lambda url: "ok.example" in url)
        self.assertEqual(opened, ["https://ok.example/1"])
        self.assertEqual(found["1"]["source"], "Báo OK")

    def test_the_default_check_rejects_local_addresses(self):
        issue = {"stories": [story(1, ("Nội bộ", "http://127.0.0.1/bai"), ("Máy này", "http://localhost/bai"))]}
        opened = []
        self.assertEqual(images.collect_images(issue, download=opened.append), {})
        self.assertEqual(opened, [])

    def test_two_stories_do_not_share_one_picture(self):
        same = page('<meta property="og:image" content="https://a.example/chung.jpg">')
        other = page('<meta property="og:image" content="https://b.example/rieng.jpg">')
        pages = {"https://a.example/1": same, "https://a.example/2": same, "https://b.example/2": other}
        issue = {"stories": [story(1, ("Báo A", "https://a.example/1")),
                             story(2, ("Báo A", "https://a.example/2"), ("Báo B", "https://b.example/2"))]}
        found = collect(issue, download=pages.__getitem__)
        self.assertEqual(found["1"]["url"], "https://a.example/chung.jpg")
        self.assertEqual(found["2"]["url"], "https://b.example/rieng.jpg")


if __name__ == "__main__":
    unittest.main()
