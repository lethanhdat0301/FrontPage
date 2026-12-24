"""Test cho check.py. Chạy: python -m unittest discover agents"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402

TEXT = "Emergency calls rose 3,000% in December, Cloudflare said."
QUOTE = "Emergency calls rose 3,000% in December"
OTHER = "Emergency calls rose 2,800% in December"


def doc(doc_id, org, rank="C", text=TEXT, **kw):
    return {"doc_id": doc_id, "item_id": doc_id, "url": f"https://{doc_id}.example.com/a", "title": "A title here",
            "summary": "", "source": org, "org": org, "rank": rank, "found_by": "collector", "arxiv_id": None,
            "fulltext": text, "fulltext_status": "ok", "error": None, **kw}


def ev(doc_id, quote=QUOTE, **kw):
    return {"doc_id": doc_id, "quote": quote, "self_reported": False, "citing": None, **kw}


def claim(text, evidence, conflicts=()):
    return {"id": "c1", "text": text, "kind": "số liệu", "evidence": list(evidence), "conflicts": list(conflicts)}


def docs(*items):
    return {d["doc_id"]: d for d in items}


class QuoteTest(unittest.TestCase):
    def test_quote_must_be_verbatim_and_long_enough(self):
        d = doc("d1", "A")
        self.assertTrue(check.quote_ok("emergency  calls rose 3,000% in December", d))
        self.assertFalse(check.quote_ok(OTHER, d))
        self.assertFalse(check.quote_ok("3,000%", d))
        self.assertFalse(check.quote_ok("", d))

    def test_japanese_and_chinese_quotes_have_no_spaces(self):
        page = "富士通は12月22日、生成AIを活用した新しい開発支援サービスを日本国内で開始すると発表した。料金は月額3,000円からとなる。"
        d = doc("d1", "ITmedia", text=page)
        self.assertTrue(check.quote_ok("生成AIを活用した新しい開発支援サービスを日本国内で開始すると発表した", d))
        self.assertTrue(check.quote_ok("料金は月額3,000円からとなる", d))
        self.assertFalse(check.quote_ok("発表した", d))                      # quá ngắn
        self.assertFalse(check.quote_ok("料金は月額3,000円からとなり、来年は値上げする", d))  # không có trong bài

    def test_japanese_quote_cannot_cut_a_number(self):
        d = doc("d1", "ITmedia", text="新サービスの料金は月額13,000円からとなる見込みだ。")
        self.assertFalse(check.quote_ok("3,000円からとなる見込みだ", d))

    def test_curly_quotes_and_dashes_do_not_matter(self):
        d = doc("d1", "A", text="The company\u2019s chief said \u201cwe are ready\u201d \u2014 again.")
        self.assertTrue(check.quote_ok('The company\'s chief said "we are ready" - again', d))

    def test_quote_cannot_cut_a_number_or_word(self):
        cases = [("3,000% in December, Cloudflare said", "Calls rose 13,000% in December, Cloudflare said."),
                 ("the startup is now valued at $2.", "The startup is now valued at $2.5 billion."),
                 ("the startup is now valued at $2", "The startup is now valued at $2 billion."),
                 ("$100 billion for new fabs", "It will spend NT$100 billion for new fabs."),
                 ("rose sharply in the Euro", "Prices rose sharply in the European market.")]
        for quote, page in cases:
            with self.subTest(quote):
                self.assertFalse(check.quote_ok(quote, doc("d1", "A", text=page)))
        self.assertTrue(check.quote_ok("$100 billion for new fabs", doc("d1", "A", text="It has US$100 billion for new fabs.")))
        self.assertTrue(check.quote_ok("Prices rose sharply in 2026", doc("d1", "A", text="Prices rose sharply in 2026. Then fell.")))

    def test_whole_match_later_in_the_page_still_counts(self):
        d = doc("d1", "A", text="It rose 13,000% in a single month. Yes, 3,000% in a single month was the forecast.")
        self.assertTrue(check.quote_ok("3,000% in a single month", d))

    def test_title_of_searched_article_is_not_evidence(self):
        # Tiêu đề bài tìm thêm do model viết ra, không phải do code tải về.
        found = doc("d1", "Reuters", found_by="search", title="Acme buys Terra Security for $2 billion", text="")
        self.assertFalse(check.quote_ok("Acme buys Terra Security for $2 billion", found))

    def test_quote_cannot_span_title_and_body(self):
        d = doc("d1", "A", title="Calls are rising fast", text="Cloudflare said so on Monday")
        self.assertFalse(check.quote_ok("Calls are rising fast Cloudflare said so", d))
        self.assertTrue(check.quote_ok("Calls are rising fast", d))


class IndependentTest(unittest.TestCase):
    def count(self, all_docs, evidence, trusted=frozenset({"reuters.com"})):
        return check.count_independent(evidence, docs(*all_docs), set(trusted))

    def test_independent_count(self):
        a, b, c = doc("d1", "A"), doc("d2", "B"), doc("d3", "C")
        cases = [
            ("hai tổ chức", [a, b], [ev("d1"), ev("d2")], 2),
            ("cùng tổ chức", [a, doc("d2", "A")], [ev("d1"), ev("d2")], 1),
            ("bài này dẫn bài kia", [a, b], [ev("d1"), ev("d2", citing="d1")], 1),
            ("dẫn theo tên báo có trong danh sách", [a, b], [ev("d1"), ev("d2", citing="a")], 1),
            ("cùng dẫn một báo", [b, c], [ev("d2", citing="Reuters"), ev("d3", citing="reuters")], 1),
            ("một bài tự có nguồn, một bài dẫn báo", [b, c], [ev("d2"), ev("d3", citing="Reuters")], 2),
            ("cùng một paper", [doc("d1", "Cornell", arxiv_id="2612.1"), doc("d2", "HF", arxiv_id="2612.1")],
             [ev("d1"), ev("d2")], 1),
            ("bài tìm thêm ngoài danh sách", [a, doc("d2", "Blog", found_by="search", url="https://blog.example/x")],
             [ev("d1"), ev("d2")], 1),
            ("bài tìm thêm trong danh sách",
             [a, doc("d2", "Reuters", found_by="search", url="https://www.reuters.com/x")], [ev("d1"), ev("d2")], 2),
            ("chính hãng nói về mình", [a, b], [ev("d1", self_reported=True), ev("d2")], 1),
            ("báo chỉ thuật lại lời hãng", [a, b], [ev("d1", self_reported=True), ev("d2", citing="d1")], 0),
            ("hai báo cùng thuật lại lời một hãng", [a, b], [ev("d1", stated_by="Microsoft"), ev("d2", stated_by="Microsoft")], 0),
            ("một báo thuật lại lời hãng, một báo tự xác nhận", [a, b], [ev("d1", stated_by="Microsoft"), ev("d2")], 1),
        ]
        for name, all_docs, evidence, expected in cases:
            with self.subTest(name):
                self.assertEqual(self.count(all_docs, evidence), expected)

    def test_same_outlet_under_different_names(self):
        b, c = doc("d2", "B"), doc("d3", "C")
        for one, other in [("The New York Times", "New York Times"), ("Reuters", "hãng tin Reuters"), ("NYT", "New York Times"),
                           ("báo Tuổi Trẻ", "Tuoi Tre"), ("VTV.vn", "VTV"), ("AP", "Associated Press")]:
            with self.subTest(one):
                self.assertEqual(self.count([b, c], [ev("d2", citing=one), ev("d3", citing=other)]), 1)
        cnbc = doc("d1", "Kênh kinh tế Mỹ", source="CNBC Technology")
        self.assertEqual(self.count([cnbc, b], [ev("d1"), ev("d2", citing="CNBC")]), 1)

    def test_our_sources_stay_separate_from_each_other(self):
        path = Path(__file__).resolve().parent.parent / "collector" / "sources.json"
        first = {s["org"]: s for s in json.loads(path.read_text(encoding="utf-8"))}
        found = [doc(f"d{n}", s["org"], source=s["name"]) for n, s in enumerate(first.values())]
        self.assertEqual(self.count(found, [ev(d["doc_id"]) for d in found]), len(found))

    def test_trusted_matches_subdomain_not_lookalike(self):
        trusted = {"reuters.com"}
        self.assertTrue(check.is_trusted("https://www.reuters.com/a", trusted))
        self.assertTrue(check.is_trusted("https://reuters.com/a", trusted))
        self.assertFalse(check.is_trusted("https://fakereuters.com/a", trusted))
        self.assertFalse(check.is_trusted("https://reuters.com.evil.io/a", trusted))

    def test_trusted_list_file_loads(self):
        self.assertIn("reuters.com", check.load_trusted())

    def test_trusted_list_follows_the_qaci_source_grades(self):
        # Danh sách "Nguồn tin theo lab QACI": hạng A, B, C làm căn cứ được; hạng D là lời của hãng, hạng E chỉ để phát hiện tin.
        trusted = check.load_trusted()
        for url in ("https://www.cisa.gov/news", "https://nvd.nist.gov/vuln/detail/x", "https://csrc.nist.gov/projects/pqc",
                    "https://baochinhphu.vn/a.htm", "https://e.vnexpress.net/news/a", "https://vietnamnet.vn/a", "https://asia.nikkei.com/a",
                    "https://www.itmedia.co.jp/news/a", "https://therecord.media/a", "https://www.darkreading.com/a",
                    "https://www.nature.com/articles/x", "https://journals.aps.org/prxquantum/x", "https://physicsworld.com/a/x"):
            with self.subTest(url):
                self.assertTrue(check.is_trusted(url, trusted))
        for url in ("https://openai.com/news/x", "https://www.anthropic.com/news/x", "https://fpt.com/vi/tin-tuc/x",
                    "https://thequantuminsider.com/x", "https://simonwillison.net/x", "https://news.ycombinator.com/item",
                    "https://www.gartner.com/x", "https://arxiv.org/abs/1", "https://www.nikkei.com/x", "https://www.stanford.edu/x"):
            with self.subTest(url):
                self.assertFalse(check.is_trusted(url, trusted))


class LabelTest(unittest.TestCase):
    TEXT_VI = "Cuộc gọi ứng cứu tăng 3.000% trong tháng 12"

    def label(self, all_docs, evidence, conflicts=(), text=TEXT_VI):
        return check.label_claim(claim(text, evidence, conflicts), docs(*all_docs), {"reuters.com"})

    def test_labels(self):
        a, b, top = doc("d1", "A"), doc("d2", "B"), doc("d9", "CISA", rank="A")
        conflict_doc = doc("d3", "C", text=OTHER)
        real = {"doc_id": "d3", "quote": OTHER, "note": "báo khác"}
        fake = {"doc_id": "d3", "quote": "Calls fell by half in the whole year", "note": ""}
        cases = [
            ("hai tổ chức", [a, b], [ev("d1"), ev("d2")], (), "xac_minh"),
            ("một nguồn hạng A", [top], [ev("d9")], (), "xac_minh"),
            ("một tổ chức", [a], [ev("d1")], (), "mot_nguon"),
            ("chỉ hãng tự nói", [a], [ev("d1", self_reported=True)], (), "theo_cong_bo"),
            ("hãng và một báo", [a, b], [ev("d1", self_reported=True), ev("d2")], (), "mot_nguon"),
            ("mâu thuẫn thật", [a, b, conflict_doc], [ev("d1"), ev("d2")], [real], "mau_thuan"),
            ("mâu thuẫn bịa", [a, b, conflict_doc], [ev("d1"), ev("d2")], [fake], "xac_minh"),
            ("trích dẫn bịa", [a], [ev("d1", OTHER)], (), "khong_co_nguon"),
            ("chỉ trang ngoài danh sách tin cậy", [doc("d1", "Blog", found_by="search")], [ev("d1")], (), "khong_co_nguon"),
            ("trang lạ tự nhận là chính hãng", [doc("d1", "Blog", found_by="search")], [ev("d1", self_reported=True)], (), "khong_co_nguon"),
            ("bài không tồn tại", [a], [ev("d7")], (), "khong_co_nguon"),
            ("hai báo cùng thuật lại lời hãng", [a, b], [ev("d1", stated_by="Microsoft"), ev("d2", stated_by="Microsoft")], (), "theo_cong_bo"),
            ("thuật lại lời hãng và một báo tự xác nhận", [a, b], [ev("d1", stated_by="Microsoft"), ev("d2")], (), "mot_nguon"),
            ("nguồn hạng A chỉ thuật lại lời hãng", [top], [ev("d9", stated_by="Microsoft")], (), "theo_cong_bo"),
            ("trang lạ thuật lại lời hãng", [doc("d1", "Blog", found_by="search")], [ev("d1", stated_by="Microsoft")], (), "khong_co_nguon"),
        ]
        for name, all_docs, evidence, conflicts, expected in cases:
            with self.subTest(name):
                self.assertEqual(self.label(all_docs, evidence, conflicts)["label"], expected)

    def test_rejected_quotes_are_kept_for_the_report(self):
        out = self.label([doc("d1", "A"), doc("d2", "B")], [ev("d1"), ev("d2", OTHER)])
        self.assertEqual(out["label"], "mot_nguon")
        self.assertEqual([e["doc_id"] for e in out["evidence"]], ["d1"])
        self.assertEqual([e["doc_id"] for e in out["rejected_quotes"]], ["d2"])

    def test_claim_number_not_in_quote_has_no_source(self):
        out = self.label([doc("d1", "A")], [ev("d1")], text="Cuộc gọi tăng 31 lần")
        self.assertEqual((out["label"], out["missing_numbers"]), ("khong_co_nguon", ["31 lần"]))

    def test_quote_language_comes_from_the_article(self):
        vi = doc("d1", "A", title="Cuộc gọi tăng mạnh", text="Cloudflare: +3.000% cho Emergency Response Team")
        out = self.label([vi], [ev("d1", "Cloudflare: +3.000% cho Emergency Response Team")], text="Tăng 3.000%")
        self.assertEqual(out["missing_numbers"], [])


class ConfidenceTest(unittest.TestCase):
    def test_candidate_confidence(self):
        cases = [(["xac_minh", "mau_thuan"], False, "cao"), (["xac_minh"], True, "thap"),
                 (["mot_nguon"], False, "trung_binh"), (["theo_cong_bo"], False, "trung_binh"),
                 (["mau_thuan", "xac_minh"], False, "thap"), (["khong_co_nguon"], False, "thap"), ([], False, "thap")]
        for labels, sponsored, expected in cases:
            with self.subTest(labels):
                self.assertEqual(check.candidate_confidence([{"label": x} for x in labels], sponsored), expected)


class OfficialSourceTest(unittest.TestCase):
    """Nguồn hạng D (trang của hãng, hiệp hội, quỹ, công ty tư vấn): trích được, nhưng không bao giờ là nguồn độc lập."""

    def label(self, *all_docs, evidence):
        return check.label_claim(claim("Emergency calls rose 3.000% in December", evidence), docs(*all_docs), {"reuters.com"})["label"]

    def blog(self, doc_id, **kw):
        return doc(doc_id, "OpenAI", rank="D", found_by="search", url="https://openai.com/news/x", **kw)

    def test_official_page_alone_is_the_companys_word(self):
        self.assertEqual(self.label(self.blog("d1"), evidence=[ev("d1")]), "theo_cong_bo")

    def test_official_page_does_not_confirm_a_newspaper(self):
        self.assertEqual(self.label(doc("d1", "Báo A"), self.blog("d2"), evidence=[ev("d1"), ev("d2")]), "mot_nguon")

    def test_two_official_pages_are_still_not_verified(self):
        other = doc("d2", "Gartner", rank="D", found_by="search", url="https://www.gartner.com/x")
        self.assertEqual(self.label(self.blog("d1"), other, evidence=[ev("d1"), ev("d2")]), "theo_cong_bo")

    def test_collected_rank_d_source_needs_no_flag_from_the_model(self):
        feed = doc("d2", "Google DeepMind", rank="D")
        self.assertEqual(self.label(doc("d1", "Báo A"), feed, evidence=[ev("d1"), ev("d2")]), "mot_nguon")

    def test_searched_page_on_neither_list_is_still_no_source(self):
        stray = doc("d1", "Blog", rank="?", found_by="search", url="https://blog.example/x")
        self.assertEqual(self.label(stray, evidence=[ev("d1", self_reported=True)]), "khong_co_nguon")

    def test_newsletter_or_community_page_is_never_independent_either(self):
        post = doc("d2", "Simon Willison", rank="E", found_by="search", url="https://simonwillison.net/2026/x")
        self.assertEqual(self.label(post, evidence=[ev("d2")]), "theo_cong_bo")
        self.assertEqual(self.label(doc("d1", "Báo A"), post, evidence=[ev("d1"), ev("d2")]), "mot_nguon")
        self.assertEqual(self.label(self.blog("d1"), post, evidence=[ev("d1"), ev("d2")]), "theo_cong_bo")

    def test_list_entry_with_a_path_matches_only_that_part_of_the_site(self):
        sites = {"github.com/sierra-research/tau-bench", "tldr.tech/ai", "openai.com"}
        for url in ("https://github.com/sierra-research/tau-bench", "https://github.com/Sierra-Research/tau-bench/blob/main/README.md",
                    "https://www.tldr.tech/ai/2026-12-22", "https://tldr.tech/ai?x=1", "https://openai.com/news/x"):
            with self.subTest(url):
                self.assertTrue(check.is_trusted(url, sites))
        for url in ("https://github.com/sierra-research/other", "https://github.com/sierra-research/tau-bench-2", "https://github.com/",
                    "https://tldr.tech/crypto", "https://tldr.tech/airdrop", "https://evil.io/github.com/sierra-research/tau-bench"):
            with self.subTest(url):
                self.assertFalse(check.is_trusted(url, sites))

    def test_community_list_file(self):
        community, official, trusted = check.load_community(), check.load_official(), check.load_trusted()
        self.assertEqual((community & official, community & trusted), (set(), set()))
        for url in ("https://simonwillison.net/2026/x", "https://news.ycombinator.com/item?id=1", "https://huggingface.co/papers/2612.1",
                    "https://github.com/trending", "https://www.deeplearning.ai/the-batch/issue-1", "https://scottaaronson.blog/?p=1"):
            with self.subTest(url):
                self.assertTrue(check.is_trusted(url, community))
        for url in ("https://huggingface.co/deepseek-ai/x", "https://github.com/sierra-research/tau-bench"):
            with self.subTest(url):
                self.assertTrue(check.is_trusted(url, official))
                self.assertFalse(check.is_trusted(url, community))
        self.assertFalse(check.is_trusted("https://github.com/someone/repo", community | official | trusted))

    def test_unreadable_sites_stay_independent_when_the_collector_has_the_article(self):
        unreadable, trusted = check.load_unreadable(), check.load_trusted()
        self.assertEqual(unreadable, {"bloomberg.com", "vietnamplus.vn"})
        self.assertLessEqual(unreadable, trusted)
        feed = doc("d2", "Bloomberg", url="https://www.bloomberg.com/news/x")
        self.assertEqual(self.label(doc("d1", "Báo A"), feed, evidence=[ev("d1"), ev("d2")]), "xac_minh")

    def test_official_list_file(self):
        official, trusted = check.load_official(), check.load_trusted()
        self.assertEqual(official & trusted, set())
        for url in ("https://openai.com/news/x", "https://www.anthropic.com/news/x", "https://blogs.nvidia.com/x", "https://fpt.com/vi/x",
                    "https://www.microsoft.com/en-us/security/blog/x", "https://www.gartner.com/x", "https://thequantuminsider.com/x"):
            with self.subTest(url):
                self.assertTrue(check.is_trusted(url, official))
        for url in ("https://simonwillison.net/x", "https://news.ycombinator.com/item", "https://www.reuters.com/x", "https://github.com/x"):
            with self.subTest(url):
                self.assertFalse(check.is_trusted(url, official))


if __name__ == "__main__":
    unittest.main()
