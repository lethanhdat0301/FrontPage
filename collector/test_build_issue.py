"""Test cho build_issue.py. Chạy: python -m unittest discover collector"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_issue  # noqa: E402


def item(item_id, source, rank, title, org=None, **extra):
    return {"id": item_id, "title": title, "summary": "", "source_url": f"https://example.com/{item_id}",
            "published_date": "2026-12-22T09:00:00+07:00", "source": source, "group": "Quốc tế", "org": org or source,
            "rank": rank, "collected_at": "2026-12-24T08:00:00+07:00", "extra": extra}


RAW = {
    "week": "2026-W52",
    "updated_at": "2026-12-24T21:44:24+07:00",
    "sources": [{"source": "Báo A", "status": "ok"}],
    "items": [
        item("a1", "Báo A", "B", "Microsoft warns of unpatched Windows SMB flaw"),
        item("b1", "Báo B", "C", "Microsoft shares mitigations for unpatched Windows SMB flaw"),
        item("b2", "Báo B", "C", "Tesla delivers first Cybercab to a private buyer"),
        item("c1", "CISA KEV", "A", "CVE-2026-1: Example vulnerability", vendor="Example"),
        item("p1", "Hugging Face Daily Papers", "E", "A paper about agents", upvotes=7),
        item("p2", "Hugging Face Daily Papers", "E", "A paper about robots", upvotes=42),
        item("x1", "arXiv cs.AI", "D", "Another paper about Windows SMB flaw unpatched"),
        item("a2", "Báo A", "B", "Apple patches iPhone zero-day"),
    ],
}

EDITORIAL = {
    "fields": ["An ninh mạng", "Robot"],
    "numberOrder": [1],
    "stories": [
        {"id": 1, "field": 0, "short": "Lỗi SMB", "title": "Lỗi SMB chưa vá",
         "what": "Chuyện gì.", "number": {"value": "1", "meaning": "Lỗi"},
         "items": ["b1", "a1", "b2", "c1"]},
        {"id": 2, "field": 1, "short": "Cybercab", "title": "Tesla giao Cybercab",
         "what": "Chuyện gì.", "items": ["b2"]},
    ],
}


class ShortlistTest(unittest.TestCase):
    def test_same_event_from_two_papers_is_one_cluster(self):
        clusters = build_issue.cluster_news(RAW["items"][:3])
        sizes = sorted(len(c) for c in clusters)
        self.assertEqual(sizes, [1, 2])

    def test_hot_score_is_the_number_of_organisations_reporting(self):
        cluster = [RAW["items"][0], RAW["items"][1], RAW["items"][2]]  # Báo A một bài, Báo B hai bài
        self.assertEqual(build_issue.source_count(cluster), 2)
        feeds = [item("x1", "arXiv cs.AI", "D", "T", org="Cornell"), item("x2", "arXiv cs.CR", "D", "T", org="Cornell")]
        self.assertEqual(build_issue.source_count(feeds), 1)  # hai chuyên mục của cùng một tổ chức là một nguồn

    def test_shortlist_is_sorted_by_number_of_sources_not_by_their_rank(self):
        items = [item("k1", "Cơ quan K", "A", "Regulator fines chip maker over export breach"),
                 item("e1", "Blog E", "E", "Robot dog learns to open doors alone"),
                 item("e2", "Blog F", "E", "Robot dog learns to open doors by itself alone")]
        news = build_issue.build_shortlist({"week": "2026-W52", "items": items})["news"]
        self.assertEqual([(c["score"], c["sources"]) for c in news], [(2, ["Blog E", "Blog F"]), (1, ["Cơ quan K"])])

    def test_equal_number_of_sources_puts_higher_ranked_sources_first(self):
        items = [item("e1", "Blog E", "E", "Robot dog learns to open doors alone"),
                 item("k1", "Cơ quan K", "A", "Regulator fines chip maker over export breach")]
        news = build_issue.build_shortlist({"week": "2026-W52", "items": items})["news"]
        self.assertEqual([c["sources"] for c in news], [["Cơ quan K"], ["Blog E"]])

    def test_shortlist_separates_news_papers_and_vulnerabilities(self):
        shortlist = build_issue.build_shortlist(RAW)
        news_ids = {it["id"] for c in shortlist["news"] for it in c["items"]}
        self.assertEqual(news_ids, {"a1", "a2", "b1", "b2"})
        self.assertEqual(shortlist["news"][0]["sources"], ["Báo A", "Báo B"])
        self.assertEqual([p["id"] for p in shortlist["papers"]], ["p2", "p1"])
        self.assertEqual(shortlist["exploited_vulnerabilities"][0]["vendor"], "Example")


class BuildIssueTest(unittest.TestCase):
    def test_sources_and_links_come_from_raw_items(self):
        issue = build_issue.build_issue(RAW, EDITORIAL)
        story = issue["stories"][0]
        self.assertEqual(story["sources"], 3)  # Báo B có hai bài nhưng chỉ tính một nguồn
        self.assertEqual(story["from"], "CISA KEV, Báo A, Báo B")  # nguồn hạng cao lên trước
        self.assertEqual([link["url"] for link in story["links"]],
                         ["https://example.com/c1", "https://example.com/a1", "https://example.com/b1", "https://example.com/b2"])
        self.assertNotIn("items", story)
        self.assertEqual(story["title"], "Lỗi SMB chưa vá")

    def test_links_show_one_article_per_source_first(self):
        editorial = copy.deepcopy(EDITORIAL)
        editorial["stories"][1]["items"] = ["a1", "a2", "b2"]
        story = build_issue.build_issue(RAW, editorial)["stories"][1]
        self.assertEqual([link["url"].rsplit("/", 1)[1] for link in story["links"]], ["a1", "b2", "a2"])
        self.assertEqual(story["sources"], 2)

    def test_issue_dates_follow_the_week(self):
        issue = build_issue.build_issue(RAW, EDITORIAL)["issue"]
        self.assertEqual(issue["meeting"], "Giao ban thứ hai, 28/12/2026")
        self.assertEqual(issue["meetingShort"], "Thứ hai 28/12")
        self.assertEqual(issue["updated"], "21:44 ngày 24/12/2026")
        self.assertEqual(issue["sources"], "8 tin của 5 nguồn")

    def test_editorial_can_override_issue_text(self):
        editorial = dict(EDITORIAL, issue={"note": "Đã duyệt."})
        self.assertEqual(build_issue.build_issue(RAW, editorial)["issue"]["note"], "Đã duyệt.")

    def test_unknown_verification_field_does_not_break_build(self):
        editorial = copy.deepcopy(EDITORIAL)
        editorial["stories"][0]["verification"] = {"confidence": "cao", "claims_used": ["a1:c1"], "extra_sources": []}
        self.assertEqual(build_issue.build_issue(RAW, editorial)["stories"][0]["verification"]["confidence"], "cao")

    def assert_rejected(self, change, expected):
        editorial = copy.deepcopy(EDITORIAL)
        change(editorial)
        with self.assertRaises(build_issue.IssueError) as caught:
            build_issue.build_issue(RAW, editorial)
        self.assertIn(expected, str(caught.exception))

    def test_unknown_raw_item_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1]["items"].append("khong-co"), "không tìm thấy tin gốc khong-co")

    def test_story_without_raw_items_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(items=[]), "cần ít nhất một mã tin gốc")

    def test_missing_text_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(what=" "), "thiếu what")

    def test_missing_field_list_is_rejected(self):
        self.assert_rejected(lambda e: e.update(fields=[]), "Thiếu danh sách fields.")

    def test_field_out_of_range_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(field=2), "field phải từ 0 đến 1")

    def test_stories_are_sorted_by_number_of_sources_and_the_top_one_leads(self):
        editorial = copy.deepcopy(EDITORIAL)
        editorial["stories"].reverse()  # người viết để tin một nguồn lên trước và đánh dấu nó là tin chính
        editorial["stories"][0]["lead"] = True
        stories = build_issue.build_issue(RAW, editorial)["stories"]
        self.assertEqual([(s["id"], s["sources"], s.get("lead")) for s in stories], [(1, 3, True), (2, 1, None)])

    def test_stories_with_equal_sources_keep_the_order_they_were_written_in(self):
        editorial = copy.deepcopy(EDITORIAL)
        editorial["stories"] = [dict(editorial["stories"][1], id=n, items=[i]) for n, i in ((7, "a2"), (3, "b2"), (5, "a1"))]
        editorial["numberOrder"] = []
        self.assertEqual([s["id"] for s in build_issue.build_issue(RAW, editorial)["stories"]], [7, 3, 5])

    def test_opinion_written_in_an_old_editorial_never_reaches_the_page(self):
        editorial = copy.deepcopy(EDITORIAL) | {"priorities": ["Hành động ngay", "Theo dõi sát", "Quan sát"]}
        for story in editorial["stories"]:
            story.update(todo="Làm gì.", why="Vì sao.", priority=7)  # mức ưu tiên cũ, kể cả số sai, không còn được xét
        issue = build_issue.build_issue(RAW, editorial)
        self.assertFalse([s for s in issue["stories"] if {"todo", "why", "priority"} & set(s)])
        self.assertNotIn("priorities", issue)
        self.assertNotIn("đề xuất", issue["issue"]["note"])
        self.assertNotIn("hận định", issue["issue"]["note"])

    def test_image_of_a_story_comes_from_the_images_file(self):
        images = {"2": {"url": "https://cdn.example/cybercab.jpg", "source": "Báo B", "page": "https://example.com/b2"}}
        by_id = {s["id"]: s for s in build_issue.build_issue(RAW, EDITORIAL, images)["stories"]}
        self.assertEqual(by_id[2]["image"], {"url": "https://cdn.example/cybercab.jpg", "source": "Báo B"})
        self.assertNotIn("image", by_id[1])

    def test_without_images_the_page_is_built_as_before(self):
        plain = build_issue.build_issue(RAW, EDITORIAL)
        self.assertEqual(build_issue.build_issue(RAW, EDITORIAL, {}), plain)
        self.assertFalse(any("image" in s for s in plain["stories"]))

    def test_image_that_is_not_an_https_link_with_a_source_is_left_out(self):
        page = "https://example.com/b2"
        for bad in ({"url": "http://cdn.example/a.jpg", "source": "Báo B", "page": page},
                    {"url": "javascript:alert(1)", "source": "Báo B", "page": page},
                    {"url": "https://cdn.example/a.jpg", "page": page}, "https://cdn.example/a.jpg", None):
            issue = build_issue.build_issue(RAW, EDITORIAL, {"2": bad})
            self.assertFalse(any("image" in s for s in issue["stories"]), bad)

    def test_image_taken_from_an_article_the_story_no_longer_links_to_is_left_out(self):
        # Người biên tập đổi items sau khi đã lấy ảnh: ảnh cũ là của sự kiện khác, không được gắn vào tin.
        stale = {"2": {"url": "https://cdn.example/smb.jpg", "source": "Báo A", "page": "https://example.com/a1"}}
        issue = build_issue.build_issue(RAW, EDITORIAL, stale)
        self.assertFalse(any("image" in s for s in issue["stories"]))
        no_page = {"2": {"url": "https://cdn.example/x.jpg", "source": "Báo B"}}
        self.assertFalse(any("image" in s for s in build_issue.build_issue(RAW, EDITORIAL, no_page)["stories"]))

    def test_images_in_an_unexpected_shape_do_not_break_the_build(self):
        plain = build_issue.build_issue(RAW, EDITORIAL)
        for odd in ([], ["x"], "abc", 7):
            self.assertEqual(build_issue.build_issue(RAW, EDITORIAL, odd), plain, odd)

    def test_image_written_by_hand_in_the_editorial_never_reaches_the_page(self):
        editorial = copy.deepcopy(EDITORIAL)
        editorial["stories"][1]["image"] = {"url": "javascript:alert(1)", "source": "Ai đó"}
        self.assertFalse(any("image" in s for s in build_issue.build_issue(RAW, editorial)["stories"]))

    def test_duplicate_id_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(id=1), "id phải là số nguyên và không trùng")

    def test_number_order_must_point_to_a_story_with_a_number(self):
        self.assert_rejected(lambda e: e.update(numberOrder=[2]), "numberOrder có id 2")

    def test_number_too_long_for_its_tile_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][0]["number"].update(value="36,2 triệu USD"), "dài quá 10 ký tự")
        self.assert_rejected(lambda e: e["stories"][0]["number"].update(meaning=""), "number cần có value và meaning")

    def test_all_problems_are_reported_together(self):
        def change(e):
            e["stories"][1].update(what="", items=["khong-co"])
        editorial = copy.deepcopy(EDITORIAL)
        change(editorial)
        with self.assertRaises(build_issue.IssueError) as caught:
            build_issue.build_issue(RAW, editorial)
        self.assertIn("thiếu what", str(caught.exception))
        self.assertIn("khong-co", str(caught.exception))


class ImagesFileTest(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "week.json"
            if text is not None:
                path.write_text(text, encoding="utf-8")
            return build_issue.load_images(path)

    def test_no_file_means_no_images(self):
        self.assertIsNone(self.load(None))

    def test_reads_the_images_of_a_file_written_by_images_py(self):
        found = {"2": {"url": "https://cdn.example/a.jpg", "source": "Báo B", "page": "https://example.com/b2"}}
        self.assertEqual(self.load(json.dumps({"week": "2026-W52", "images": found})), found)

    def test_a_file_in_the_wrong_shape_is_reported_not_a_crash(self):
        for text in ("[]", '{"images": ["x"]}', '{"images": "abc"}', "{}", "không phải json"):
            with self.assertRaises(build_issue.IssueError, msg=text):
                self.load(text)


class WriteTest(unittest.TestCase):
    def test_issue_js_is_a_script_the_page_can_load(self):
        issue = build_issue.build_issue(RAW, EDITORIAL)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "issue.js"
            build_issue.write_issue_js(issue, path)
            text = path.read_text(encoding="utf-8")
        body = text[text.index("window.FRONT_PAGE = ") + len("window.FRONT_PAGE = "):].rstrip().rstrip(";")
        self.assertEqual(json.loads(body), issue)
        self.assertIn("Lỗi SMB chưa vá", text)  # giữ nguyên tiếng Việt, không mã hóa \\u


if __name__ == "__main__":
    unittest.main()
