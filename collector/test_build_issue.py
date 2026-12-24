"""Test cho build_issue.py. Chạy: python -m unittest discover collector"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_issue  # noqa: E402


def item(item_id, source, rank, title, **extra):
    return {"id": item_id, "title": title, "summary": "", "source_url": f"https://example.com/{item_id}",
            "published_date": "2026-12-22T09:00:00+07:00", "source": source, "group": "Quốc tế", "org": "",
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
    "priorities": ["Hành động ngay", "Theo dõi sát", "Quan sát"],
    "numberOrder": [1],
    "stories": [
        {"id": 1, "field": 0, "priority": 0, "lead": True, "short": "Lỗi SMB", "title": "Lỗi SMB chưa vá",
         "what": "Chuyện gì.", "why": "Vì sao.", "todo": "Làm gì.", "number": {"value": "1", "meaning": "Lỗi"},
         "items": ["b1", "a1", "b2", "c1"]},
        {"id": 2, "field": 1, "priority": 2, "short": "Cybercab", "title": "Tesla giao Cybercab",
         "what": "Chuyện gì.", "why": "Vì sao.", "todo": "Làm gì.", "items": ["b2"]},
    ],
}


class ShortlistTest(unittest.TestCase):
    def test_same_event_from_two_papers_is_one_cluster(self):
        clusters = build_issue.cluster_news(RAW["items"][:3])
        sizes = sorted(len(c) for c in clusters)
        self.assertEqual(sizes, [1, 2])

    def test_score_counts_each_source_once_by_rank(self):
        cluster = [RAW["items"][0], RAW["items"][1], RAW["items"][2]]  # Báo A hạng B, Báo B hạng C hai bài
        self.assertEqual(build_issue.cluster_score(cluster), 4 + 3)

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
        self.assert_rejected(lambda e: e["stories"][1].update(todo=" "), "thiếu todo")

    def test_field_out_of_range_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(field=2), "field phải từ 0 đến 1")

    def test_exactly_one_lead_is_required(self):
        self.assert_rejected(lambda e: e["stories"][1].update(lead=True), "Cần đúng một tin có lead")
        self.assert_rejected(lambda e: e["stories"][0].pop("lead"), "Cần đúng một tin có lead")

    def test_duplicate_id_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][1].update(id=1), "id phải là số nguyên và không trùng")

    def test_number_order_must_point_to_a_story_with_a_number(self):
        self.assert_rejected(lambda e: e.update(numberOrder=[2]), "numberOrder có id 2")

    def test_number_too_long_for_its_tile_is_rejected(self):
        self.assert_rejected(lambda e: e["stories"][0]["number"].update(value="36,2 triệu USD"), "dài quá 10 ký tự")
        self.assert_rejected(lambda e: e["stories"][0]["number"].update(meaning=""), "number cần có value và meaning")

    def test_all_problems_are_reported_together(self):
        def change(e):
            e["stories"][1].update(todo="", items=["khong-co"])
        editorial = copy.deepcopy(EDITORIAL)
        change(editorial)
        with self.assertRaises(build_issue.IssueError) as caught:
            build_issue.build_issue(RAW, editorial)
        self.assertIn("thiếu todo", str(caught.exception))
        self.assertIn("khong-co", str(caught.exception))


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
