"""Test cho evaluate.py. Chạy: python -m unittest discover agents"""
import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate  # noqa: E402
import store  # noqa: E402
from fakes import item, raw  # noqa: E402
from test_check import QUOTE, doc  # noqa: E402
from test_crawl import WEEK, Folder  # noqa: E402

LONG = "Một câu rất dài. " * 30


def claim(claim_id, label, *doc_ids, missing=(), rejected=0):
    entry = {"quote": QUOTE, "self_reported": False, "citing": None}
    return {"id": claim_id, "text": "Khẳng định", "kind": "sự kiện", "label": label, "conflicts": [], "missing_numbers": list(missing),
            "evidence": [{**entry, "doc_id": d} for d in doc_ids],
            "rejected_quotes": [{**entry, "doc_id": "d1"}] * rejected + [{"doc_id": "d1", "quote": "x", "note": "trái"}] * rejected}


def story(story_id, field, confidence, items, claims, **more):
    return {"id": story_id, "field": field, "short": "Tên", "title": "Tiêu đề", "headline": "Câu", "summary": "Tóm tắt.",
            "what": "Chuyện.", "items": items,
            "verification": {"confidence": confidence, "claims_used": claims, "extra_sources": []}, **more}


class Saved(Folder):
    """Một tuần nhỏ: ba ứng viên, một bài tìm thêm tin cậy, một bài tìm thêm ở trang lạ."""

    def setUp(self):
        super().setUp()
        store.save("raw", WEEK, raw(*[item(x) for x in "abcd"]))
        blog = doc("d2", "Blog", found_by="search", url="https://blog.example/x", item_id=None)
        reuters = doc("d2", "Reuters", found_by="search", url="https://www.reuters.com/x", item_id=None)
        closed = doc("d3", "AP", found_by="search", url="https://apnews.com/x", item_id=None, text="", fulltext_status="failed")
        store.save("evidence", WEEK, {"week": WEEK, "warnings": [], "candidates": [
            {"id": "a", "item_ids": ["a"], "field": 0, "kind": "news", "docs": [doc("d1", "Báo A", item_id="a"), blog, closed],
             "search": {"returned": 4, "outside_trusted": 2}},
            {"id": "b", "item_ids": ["b"], "field": 0, "kind": "news", "docs": [doc("d1", "Báo B", item_id="b"), reuters]},
            {"id": "c", "item_ids": ["c"], "field": 1, "kind": "news", "docs": [doc("d1", "Báo C", item_id="c")]},
            {"id": "k", "item_ids": ["d"], "field": 1, "kind": "kev", "docs": [doc("d1", "CISA KEV", item_id="d", rank="A")]}]})
        store.save("verification", WEEK, {"week": WEEK, "complete": True, "evidence_id": "x", "candidates": [
            {"id": "a", "confidence": "trung_binh", "sponsored": False, "error": None,
             "claims": [claim("a:c1", "mot_nguon", "d1", "d2"), claim("a:c2", "khong_co_nguon", "d1", missing=["11"], rejected=1)]},
            {"id": "b", "confidence": "cao", "sponsored": False, "error": None, "claims": [claim("b:c1", "xac_minh", "d1", "d2")]},
            {"id": "c", "confidence": "cao", "sponsored": False, "error": None, "claims": [claim("c:c1", "theo_cong_bo", "d1"), claim("c:c2", "khong_co_nguon", missing=["5"])]},
            {"id": "k", "confidence": "cao", "sponsored": False, "error": None, "claims": [claim("k:c1", "xac_minh", "d1")]}]})

    def draft(self):
        store.save("draft", WEEK, {"fields": ["AI", "An ninh mạng", "Lượng tử"], "stories": [
            story(1, 0, "trung_binh", ["a"], ["a:c1"], number={"value": "5%", "meaning": "m"}, what=LONG),
            story(2, 0, "cao", ["b"], ["b:c1"])]})

    def editorial(self):
        path = store.path("editorial", WEEK)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"stories": [{"title": "Một", "items": ["a", "zz"]}, {"title": "Hai", "items": ["c"]},
                                                {"title": "Ba", "items": ["zz"]}, {"title": "Bốn", "items": ["b"]}]}), encoding="utf-8")


class ScoreTest(Saved):
    def test_crawl_and_verify_are_scored_from_saved_files(self):
        got = evaluate.score(WEEK)
        expected = {"ung_vien": 4, "linh_vuc_mong_nhat": 0, "bai_tim_them": 3, "bai_tim_them_dung_duoc": 33.3, "bai_ngoai_danh_sach": 3,
                    "khang_dinh": 6, "khang_dinh_dung_duoc": 66.7, "khang_dinh_xac_minh": 33.3, "khang_dinh_theo_cong_bo": 16.7,
                    "cau_trich_bi_loai": 12.5, "cau_trich_khong_duoc_tinh": 14.3, "bao_thieu_so": 1,
                    "su_kien_tin_cay_cao": 3, "su_kien_bi_loai": 0}
        self.assertEqual({key: got[key] for key in expected}, expected)

    def test_quote_of_an_article_no_longer_in_the_evidence_is_skipped(self):
        saved = store.load("verification", WEEK)
        saved["candidates"][1]["claims"][0]["evidence"][1]["doc_id"] = "d9"
        store.save("verification", WEEK, saved)
        self.assertEqual(evaluate.score(WEEK)["cau_trich_khong_duoc_tinh"], 16.7)

    def test_official_page_found_by_search_is_usable_and_counted_apart(self):
        saved = store.load("evidence", WEEK)
        blog = saved["candidates"][0]["docs"][1]
        blog.update(url="https://openai.com/news/x", rank="D")
        store.save("evidence", WEEK, saved)
        got = evaluate.score(WEEK)
        self.assertEqual((got["bai_tim_them_dung_duoc"], got["bai_cong_bo_goc"], got["bai_ngoai_danh_sach"]), (66.7, 1, 2))
        blog.update(url="https://simonwillison.net/x", rank="E")
        store.save("evidence", WEEK, saved)
        got = evaluate.score(WEEK)
        self.assertEqual((got["bai_tim_them_dung_duoc"], got["bai_cong_bo_goc"], got["bai_ban_tin"]), (66.7, 0, 1))

    def test_no_draft_and_no_editorial_leave_blanks(self):
        got = evaluate.score(WEEK)
        for key in ("so_tin", "su_kien_lon_bi_bo", "bien_tap_co_trong_ung_vien", "bien_tap_co_trong_ban_nhap"):
            self.assertIsNone(got[key], key)

    def test_draft_is_scored(self):
        self.draft()
        got = evaluate.score(WEEK)
        self.assertNotIn("tin_hanh_dong_ngay", got)  # mức ưu tiên đã bỏ
        expected = {"so_tin": 2, "linh_vuc_nhieu_tin_nhat": 2, "linh_vuc_khong_co_tin": 1, "tin_tin_cay_cao": 1,
                    "truong_qua_dai": 1, "tin_khong_co_con_so": 1, "su_kien_lon_bi_bo": 1}
        self.assertEqual({key: got[key] for key in expected}, expected)

    def test_hotter_event_left_out_of_the_draft_is_counted(self):
        self.draft()
        self.assertEqual(evaluate.score(WEEK)["su_kien_nong_bi_bo"], 0)  # mọi sự kiện đều chỉ có một nguồn
        store.save("raw", WEEK, raw(*[item(x) for x in "abcd"], item("e", source="Báo E")))
        evidence = store.load("evidence", WEEK)
        evidence["candidates"][2]["item_ids"] = ["c", "e"]  # sự kiện c có hai nguồn, bản nháp chỉ dùng a và b
        store.save("evidence", WEEK, evidence)
        self.assertEqual(evaluate.score(WEEK)["su_kien_nong_bi_bo"], 1)

    def test_hand_written_issue_is_the_yardstick_when_it_exists(self):
        self.draft()
        self.editorial()
        got = evaluate.score(WEEK)
        self.assertEqual((got["bien_tap_co_trong_ung_vien"], got["bien_tap_co_trong_ban_nhap"]), (75.0, 50.0))

    def test_cost_counts_only_the_latest_answer_of_each_step(self):
        cache = store.ROOT / "data" / "llm-cache"
        cache.mkdir(parents=True)
        files = [("triage-old", {"user": f"Tuần {WEEK}. tin"}, 9.0, 100), ("triage-new", {"user": f"Tuần {WEEK}. tin"}, 1.0, 200),
                 ("triage-w51", {"user": "Tuần 2026-W51. tin"}, 5.0, 300), ("search-a-1", {"user": "x"}, 0.25, 100),
                 ("search-zz-1", {"user": "x"}, 7.0, 100), ("verify-a-1", {"user": "x"}, 0.5, 100), ("verify-b-1", {"user": "x"}, 0.5, 100),
                 ("summarize-1", {"user": f"Tuần {WEEK}."}, 0.75, 100), ("summarize-fix-1", {"user": f"Tuần {WEEK}."}, 0.5, 100)]
        for name, request, cost, modified in files:
            path = cache / f"{name}.json"
            path.write_text(json.dumps({"request": request, "response": {}, "cost_usd": cost}), encoding="utf-8")
            os.utime(path, (modified, modified))
        (cache / "verify-c-1.json").write_text(json.dumps({"request": {"user": "x"}, "error": "từ chối", "refused": True}), encoding="utf-8")
        got = evaluate.score(WEEK)
        self.assertEqual([got[f"chi_phi_{step}"] for step in ("chon_tin", "tim_nguon", "kiem_chung", "tong_hop", "tong")],
                         [1.0, 0.25, 1.0, 1.25, 3.5])


class RenderTest(Saved):
    def test_table_groups_by_step_and_skips_blanks(self):
        text = evaluate.render(WEEK, evaluate.score(WEEK))
        for words in ("Bảng điểm tuần 2026-W52", "Kiểm chứng", "Khẳng định bị báo thiếu số", "66,7%"):
            self.assertIn(words, text)
        self.assertNotIn("Số tin trong bản nháp", text)

    def test_comparison_says_which_way_each_number_moved(self):
        now = evaluate.score(WEEK)
        before = {**now, "bao_thieu_so": 23, "khang_dinh_dung_duoc": 60.0, "ung_vien": 4}
        lines = evaluate.render(WEEK, now, before).splitlines()
        self.assertRegex(next(x for x in lines if "báo thiếu số" in x), r"23\s+1\s+-22\s+tốt hơn")
        self.assertRegex(next(x for x in lines if "dùng được để viết" in x), r"60,0%\s+66,7%\s+\+6,7\s+tốt hơn")
        self.assertRegex(next(x for x in lines if "Số ứng viên" in x), r"4\s+4\s+0\s*$")


class CommandTest(Saved):
    def main(self, *argv):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return evaluate.main(["--week", WEEK, *argv])

    def test_save_then_compare(self):
        saved = store.ROOT / "truoc.json"
        self.assertEqual(self.main("--save", str(saved)), 0)
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["scores"]["khang_dinh"], 6)
        self.assertEqual(self.main("--against", str(saved)), 0)
        self.assertIn("Trước", self.out.getvalue())

    def test_missing_files_name_the_command_to_run(self):
        store.path("verification", WEEK).unlink()
        self.assertEqual(self.main(), 1)
        self.assertIn("run_week.py verify", self.err.getvalue())


if __name__ == "__main__":
    unittest.main()
