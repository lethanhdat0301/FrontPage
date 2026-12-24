"""Test không cần mạng cho collect.py. Chạy: python -m unittest discover collector"""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402

VN = collect.VN_TZ

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>Feed</title>
<item><title>Tin <![CDATA[<b>A</b> &amp; B]]></title><link>https://example.com/a</link>
<description><![CDATA[<p>T\xc3\xb3m t\xe1\xba\xaft&nbsp;A</p>]]></description><pubDate>Wed, 23 Dec 2026 12:36:17 GMT</pubDate></item>
<item><title>Tin B</title><guid>https://example.com/b</guid><pubDate>Thu, 24 Dec 26 14:24:00 +0700</pubDate></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Paper X</title><id>http://arxiv.org/abs/2612.00001v2</id>
<link rel="related" href="https://example.com/pdf"/><link rel="alternate" href="http://arxiv.org/abs/2612.00001v2"/>
<summary>Abstract X</summary><published>2026-12-22T10:00:00Z</published><updated>2026-12-23T10:00:00Z</updated></entry>
</feed>"""

RDF = b"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
<item rdf:about="https://nature.example/x"><title>Quantum result</title><link>https://nature.example/x</link>
<dc:date>2026-12-22</dc:date></item></rdf:RDF>"""

ARXIV_RSS = b"""<rss version="2.0" xmlns:arxiv="http://arxiv.org/schemas/atom"><channel>
<item><title>New one</title><link>https://arxiv.org/abs/2612.1</link><arxiv:announce_type>new</arxiv:announce_type></item>
<item><title>Old one</title><link>https://arxiv.org/abs/2601.2</link><arxiv:announce_type>replace</arxiv:announce_type></item>
</channel></rss>"""

SOURCE = {"name": "Test", "group": "G", "org": "O", "rank": "B", "type": "feed", "url": "x"}


class ParseDateTest(unittest.TestCase):
    def test_formats(self):
        cases = {
            "Wed, 23 Dec 2026 12:36:17 GMT": datetime(2026, 12, 23, 12, 36, 17, tzinfo=timezone.utc),
            "Thu, 24 Dec 26 14:24:00 +0700": datetime(2026, 12, 24, 14, 24, tzinfo=VN),
            "2026-12-22T19:00:00.000Z": datetime(2026, 12, 22, 19, tzinfo=timezone.utc),
            "2026-12-01T13:20+09:00": datetime(2026, 12, 1, 13, 20, tzinfo=timezone(timedelta(hours=9))),
            "2026-12-23": datetime(2026, 12, 23, tzinfo=timezone.utc),
            "12/23/2026 8:17:00 AM": datetime(2026, 12, 23, 8, 17, tzinfo=VN),
        }
        for text, expected in cases.items():
            self.assertEqual(collect.parse_date(text), expected, text)

    def test_unreadable(self):
        for text in (None, "", "h\u00f4m qua"):
            self.assertIsNone(collect.parse_date(text))


class WeekTest(unittest.TestCase):
    def test_bounds(self):
        start, end = collect.week_bounds("2026-W52")
        self.assertEqual(start, datetime(2026, 12, 21, tzinfo=VN))
        self.assertEqual(end, datetime(2026, 12, 28, tzinfo=VN))

    def test_week_id_uses_vietnam_time(self):
        # 17:30 UTC ch\u1ee7 nh\u1eadt 27/12 l\u00e0 00:30 th\u1ee9 2 28/12 \u1edf Vi\u1ec7t Nam.
        self.assertEqual(collect.week_id_of(datetime(2026, 12, 27, 17, 30, tzinfo=timezone.utc)), "2026-W53")

    def test_bad_week(self):
        with self.assertRaises(ValueError):
            collect.week_bounds("2026-52")


class ParseFeedTest(unittest.TestCase):
    def test_rss(self):
        a, b = collect.parse_feed(RSS)
        self.assertEqual(collect.clean_text(a["title"], 300), "Tin A & B")
        self.assertEqual(a["url"], "https://example.com/a")
        self.assertEqual(collect.clean_text(a["summary"], 600), "T\u00f3m t\u1eaft A")
        self.assertEqual(b["url"], "https://example.com/b")

    def test_atom_prefers_alternate_link_and_published(self):
        (entry,) = collect.parse_feed(ATOM)
        self.assertEqual(entry["url"], "http://arxiv.org/abs/2612.00001v2")
        self.assertEqual(entry["published"], "2026-12-22T10:00:00Z")

    def test_rdf(self):
        (entry,) = collect.parse_feed(RDF)
        self.assertEqual((entry["title"], entry["url"], entry["published"]),
                         ("Quantum result", "https://nature.example/x", "2026-12-22"))

    def test_html_page_is_rejected_with_clear_message(self):
        with self.assertRaisesRegex(ValueError, "HTML"):
            collect.parse_feed(b"\n<!DOCTYPE html>\n<html><body>Client Challenge</body></html>")

    def test_announce_type(self):
        self.assertEqual([e["announce_type"] for e in collect.parse_feed(ARXIV_RSS)], ["new", "replace"])


class JsonSourcesTest(unittest.TestCase):
    def test_hf_papers(self):
        data = json.dumps([{"paper": {"id": "2612.1", "title": "T", "summary": "S", "upvotes": 7},
                            "publishedAt": "2026-12-22T19:00:00.000Z", "title": "T"}]).encode()
        (entry,) = collect.parse_hf_papers(data)
        self.assertEqual(entry["url"], "https://huggingface.co/papers/2612.1")
        self.assertEqual(entry["extra"]["upvotes"], 7)

    def test_cisa_kev(self):
        data = json.dumps({"vulnerabilities": [{"cveID": "CVE-2026-1", "vulnerabilityName": "Bug",
                                                "dateAdded": "2026-12-23", "shortDescription": "D"}]}).encode()
        (entry,) = collect.parse_cisa_kev(data)
        self.assertEqual(entry["title"], "CVE-2026-1: Bug")
        self.assertEqual(entry["url"], "https://nvd.nist.gov/vuln/detail/CVE-2026-1")


class BuildAndMergeTest(unittest.TestCase):
    def setUp(self):
        self.start, self.end = collect.week_bounds("2026-W52")
        self.now = datetime(2026, 12, 24, 16, tzinfo=VN)

    def build(self, entries):
        return collect.build_items(SOURCE, entries, self.start, self.end, self.now)

    def test_keeps_only_items_in_week(self):
        items = self.build([
            {"title": "Trong tu\u1ea7n", "url": "https://e.com/1", "published": "2026-12-23T08:00:00+07:00"},
            {"title": "Tu\u1ea7n tr\u01b0\u1edbc", "url": "https://e.com/2", "published": "2026-12-20T23:59:00+07:00"},
            {"title": "Tu\u1ea7n sau", "url": "https://e.com/3", "published": "2026-12-28T00:00:00+07:00"},
        ])
        self.assertEqual([i["title"] for i in items], ["Trong tu\u1ea7n"])
        self.assertEqual(items[0]["published_date"], "2026-12-23T08:00:00+07:00")
        self.assertEqual((items[0]["rank"], items[0]["org"]), ("B", "O"))

    def test_week_edge_uses_vietnam_time(self):
        # 17:30 UTC ch\u1ee7 nh\u1eadt 20/12 l\u00e0 00:30 th\u1ee9 2 21/12 \u1edf Vi\u1ec7t Nam: thu\u1ed9c tu\u1ea7n 52.
        items = self.build([{"title": "S\u00e1t m\u00e9p", "url": "https://e.com/4", "published": "2026-12-20T17:30:00Z"}])
        self.assertEqual(len(items), 1)

    def test_unknown_date_is_kept_and_flagged(self):
        (item,) = self.build([{"title": "Kh\u00f4ng ng\u00e0y", "url": "https://e.com/5", "published": None}])
        self.assertIsNone(item["published_date"])
        self.assertTrue(item["date_unknown"])

    def test_skips_items_without_title_or_url(self):
        self.assertEqual(self.build([{"title": "", "url": "https://e.com/6"}, {"title": "X", "url": ""}]), [])

    def test_arxiv_versions_share_one_id(self):
        a, b = self.build([{"title": "P", "url": "http://arxiv.org/abs/2612.00001v2"},
                           {"title": "P", "url": "https://arxiv.org/abs/2612.00001"}])
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(a["source_url"], "https://arxiv.org/abs/2612.00001")

    def test_tracking_params_are_removed(self):
        a, b = self.build([{"title": "T", "url": "https://bbc.example/n?at_medium=RSS&at_campaign=rss"},
                           {"title": "T", "url": "https://e.com/p?id=5&utm_source=x"}])
        self.assertEqual(a["source_url"], "https://bbc.example/n")
        self.assertEqual(b["source_url"], "https://e.com/p?id=5")

    def test_long_summary_is_cut(self):
        (item,) = self.build([{"title": "D\u00e0i", "url": "https://e.com/7", "summary": "x" * 2000}])
        self.assertEqual(len(item["summary"]), collect.SUMMARY_MAX)

    def test_merge_does_not_duplicate_and_keeps_first_copy(self):
        first = self.build([{"title": "A", "url": "https://e.com/8", "published": "2026-12-22T08:00:00+07:00"}])
        again = self.build([{"title": "A (s\u1eeda)", "url": "https://e.com/8", "published": "2026-12-22T08:00:00+07:00"},
                            {"title": "B", "url": "https://e.com/9", "published": "2026-12-23T08:00:00+07:00"}])
        merged, added = collect.merge_items(first, again)
        self.assertEqual(added, 1)
        self.assertEqual([i["title"] for i in merged], ["B", "A"])


class SkipAnnounceTypeTest(unittest.TestCase):
    def test_replacements_are_dropped(self):
        original = collect.fetch
        collect.fetch = lambda url: ARXIV_RSS
        try:
            entries, error = collect.collect_source({**SOURCE, "skip_announce_types": ["replace", "replace-cross"]})
        finally:
            collect.fetch = original
        self.assertIsNone(error)
        self.assertEqual([e["title"] for e in entries], ["New one"])

    def test_source_error_is_reported_not_raised(self):
        original = collect.fetch
        collect.fetch = lambda url: b"not xml"
        try:
            entries, error = collect.collect_source(SOURCE)
        finally:
            collect.fetch = original
        self.assertEqual(entries, [])
        self.assertIn("ParseError", error)


if __name__ == "__main__":
    unittest.main()
