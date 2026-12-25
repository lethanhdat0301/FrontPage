"""Test cho summarize.py. Chạy: python -m unittest discover agents"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm  # noqa: E402
import store  # noqa: E402
import summarize  # noqa: E402
from fakes import FakeLLM, item, raw  # noqa: E402
from test_check import doc  # noqa: E402
from test_crawl import WEEK, Folder  # noqa: E402

FIELDS = ["AI", "An ninh mạng"]
Q1 = "Emergency calls rose 3,000% in December"
Q2 = "The company will hire 500 engineers"
Q3 = "Our model beats every rival on the test"


def made(claim_id, text, label, *evidence):
    return {"id": claim_id, "text": text, "kind": "sự kiện", "label": label, "conflicts": [], "rejected_quotes": [],
            "missing_numbers": [], "evidence": [{"doc_id": d, "quote": q, "self_reported": False, "citing": None} for d, q in evidence]}


CLAIMS = {c["id"]: c for c in [
    made("x:c1", "Cuộc gọi tăng 3.000%", "xac_minh", ("d1", Q1), ("d2", Q1)),
    made("x:c2", "Công ty tuyển 500 kỹ sư", "mot_nguon", ("d1", Q2)),
    made("y:c1", "Mô hình vượt mọi đối thủ", "theo_cong_bo", ("d1", Q3)),
    made("z:c1", "Tin chỉ có trên báo tìm thêm", "xac_minh", ("d2", Q2)),
]}
EVENTS = {"x": ["a", "b", "c"], "y": ["o"], "z": ["z"]}  # mã tin thô của từng sự kiện
SOURCES = {"a": "Báo A", "b": "Báo B", "c": "Báo C", "o": "OpenAI", "z": "Báo A"}
DOCS = {
    "x:d1": doc("d1", "Báo A", item_id="a"), "x:d2": doc("d2", "Báo B", item_id="b"), "x:d3": doc("d3", "Báo C", item_id="c"),
    "y:d1": doc("d1", "OpenAI", item_id="o"),
    "z:d1": doc("d1", "Báo A", item_id="z"),
    "z:d2": doc("d2", "Reuters", item_id=None, found_by="search", url="https://reuters.com/z"),
}


def s(text, *claims):
    return {"text": text, "claims": list(claims)}


def story(**changes):
    base = {"field": 1, "short": "Tấn công", "title": "Tấn công mạng tăng vọt",
            "headline": s("Cuộc gọi ứng cứu tăng 3.000%", "x:c1"), "summary": [s("Cuộc gọi tăng mạnh.", "x:c1")],
            "what": [s("Cuộc gọi tăng 3.000%.", "x:c1"), s("Công ty tuyển 500 kỹ sư.", "x:c2")],
            "number": {"value": "3.000%", "meaning": "Mức tăng cuộc gọi", "claims": ["x:c1"]}}
    return {**copy.deepcopy(base), **changes}


def company_story(**changes):
    """Tin chỉ dựa vào sự kiện y, là sự kiện có một nguồn đưa."""
    base = dict(title="Mô hình mới", headline=s("Mô hình mới", "y:c1"), summary=[s("Mô hình mới ra mắt.", "y:c1")],
                what=[s("Theo OpenAI, mô hình vượt mọi đối thủ.", "y:c1")], number=None)
    return story(**{**base, **changes})


class CheckStoryTest(unittest.TestCase):
    def problems(self, **changes):
        return summarize.check_story(story(**changes), CLAIMS, DOCS, FIELDS)

    def assertProblem(self, words, **changes):
        found = self.problems(**changes)
        self.assertEqual(len(found), 1, found)
        self.assertIn(words, found[0])

    def test_good_story_has_no_problem(self):
        self.assertEqual(self.problems(), [])
        self.assertEqual(self.problems(number=None), [])

    def test_sentence_number_must_come_from_its_own_claims(self):
        self.assertProblem("500", what=[s("Công ty tuyển 500 kỹ sư.", "x:c1"), s("Có thêm việc.", "x:c2")])

    def test_computed_number_is_rejected_everywhere(self):
        self.assertProblem("31 lần", headline=s("Cuộc gọi tăng 31 lần", "x:c1"))
        self.assertProblem("31 lần", title="Tấn công tăng 31 lần")
        self.assertProblem("31 lần", number={"value": "31 lần", "meaning": "Mức tăng", "claims": ["x:c1"]})
        self.assertProblem("31 lần", number={"value": "3.000%", "meaning": "Tức là 31 lần", "claims": ["x:c1"]})

    def test_title_and_short_numbers_are_checked(self):
        self.assertProblem("30", title="Tấn công tăng trong 30 ngày")
        self.assertProblem("gấp đôi", short="Tăng gấp đôi")
        self.assertEqual(self.problems(title="Cuộc gọi ứng cứu tăng 3.000%"), [])

    def test_number_split_between_value_and_meaning(self):
        self.assertEqual(self.problems(number={"value": "500", "meaning": "kỹ sư sẽ được tuyển", "claims": ["x:c2"]}), [])

    def test_sentence_without_claim_is_rejected(self):
        self.assertProblem("không dẫn khẳng định", summary=[s("Ai cũng lo.")])
        self.assertProblem("không có câu nào", what=[])

    def test_blank_text_is_rejected(self):
        self.assertProblem("title", title=" ")
        self.assertProblem("headline", headline=s(" ", "x:c1"))

    def test_unknown_claim_is_rejected(self):
        self.assertProblem("x:c9", summary=[s("Cuộc gọi tăng.", "x:c9")])

    def test_self_reported_claim_needs_attribution(self):
        plain = [s("Mô hình vượt mọi đối thủ.", "y:c1")]
        self.assertProblem("công bố", what=plain, headline=s("Mô hình mới", "y:c1"), summary=plain, number=None)
        self.assertProblem("công bố", what=[s("Giới nghiên cứu theo dõi mô hình này.", "y:c1")], headline=s("Mô hình mới", "y:c1"),
                           summary=plain, number=None)
        self.assertEqual(self.problems(what=[s("Theo OpenAI, mô hình vượt mọi đối thủ.", "y:c1")],
                                       headline=s("Mô hình mới", "y:c1"), summary=plain, number=None), [])

    def test_long_number_and_bad_positions(self):
        self.assertProblem("dài quá", number={"value": "tăng 3.000% nhé", "meaning": "Mức tăng", "claims": ["x:c1"]})
        self.assertProblem("field", field=7)


class EditorialTest(unittest.TestCase):
    def build(self, *stories):
        return summarize.to_editorial(list(stories), CLAIMS, DOCS, FIELDS, EVENTS)

    def test_items_are_every_article_of_the_event_quoted_ones_first(self):
        made_story = self.build(story(what=[s("Tuyển 500 kỹ sư.", "x:c2")], headline=s("Tuyển 500 kỹ sư", "x:c2"),
                                      summary=[s("Tuyển người.", "x:c2")], number=None))["stories"][0]
        self.assertEqual(made_story["items"], ["a", "b", "c"])  # chỉ trích Báo A, nhưng Báo B và Báo C cũng đưa sự kiện này
        made_story = self.build(story())["stories"][0]
        self.assertEqual(made_story["what"], "Cuộc gọi tăng 3.000%. Công ty tuyển 500 kỹ sư.")
        self.assertEqual(made_story["number"], {"value": "3.000%", "meaning": "Mức tăng cuộc gọi"})

    def test_story_confidence_is_lowest_claim(self):
        one = story(what=[s("Tăng.", "x:c1")])
        self.assertEqual(self.build(one)["stories"][0]["verification"], {"confidence": "cao", "claims_used": ["x:c1"], "extra_sources": []})
        self.assertEqual(self.build(story())["stories"][0]["verification"]["confidence"], "trung_binh")

    def test_only_searched_article_quoted_falls_back_to_candidate_items(self):
        only = s("Tin này.", "z:c1")
        made_story = self.build(story(headline=only, summary=[only], what=[only], number=None))["stories"][0]
        self.assertEqual(made_story["items"], ["z"])
        self.assertEqual(made_story["verification"]["extra_sources"], [{"url": "https://reuters.com/z", "source": "Reuters"}])

    def test_draft_carries_no_opinion_and_leaves_the_lead_to_the_source_count(self):
        draft = self.build(story())
        self.assertFalse({"todo", "why", "lead", "priority"} & set(draft["stories"][0]))
        self.assertNotIn("priorities", draft)
        fields = summarize.SCHEMA["properties"]["stories"]["items"]["properties"]
        self.assertFalse({"todo", "why", "lead", "priority"} & set(fields))
        self.assertFalse({"todo", "why"} & set(summarize.LIMITS))

    def test_source_count_of_a_story_covers_every_event_it_uses(self):
        by_id = {i: item(i, source=name) for i, name in SOURCES.items()}
        both = story(what=[s("Cuộc gọi tăng 3.000%.", "x:c1"), s("Theo OpenAI, mô hình vượt mọi đối thủ.", "y:c1")])
        self.assertEqual(summarize.source_count(story(), CLAIMS, DOCS, EVENTS, by_id), 3)
        self.assertEqual(summarize.source_count(company_story(), CLAIMS, DOCS, EVENTS, by_id), 1)
        self.assertEqual(summarize.source_count(both, CLAIMS, DOCS, EVENTS, by_id), 4)

    def test_number_order_lists_stories_with_numbers(self):
        self.assertEqual(self.build(story(), story(number=None), story())["numberOrder"], [1, 3])


class RunTest(Folder):
    fix_error = None
    fields = {}  # lĩnh vực của từng ứng viên, mặc định là 0
    safe = None

    def run_week(self, *answers, complete=True, claims=None):
        store.save("raw", WEEK, raw(*[item(i, source=name) for i, name in SOURCES.items()]))
        by_candidate = {}
        for claim in (claims or CLAIMS.values()):
            by_candidate.setdefault(claim["id"].split(":")[0], []).append(claim)
        evidence = {"week": WEEK, "warnings": [], "candidates": [
            {"id": c, "docs": [d for key, d in DOCS.items() if key.startswith(c + ":")]} for c in by_candidate]}
        store.save("evidence", WEEK, evidence)
        store.save("verification", WEEK, {"week": WEEK, "complete": complete, "evidence_id": store.fingerprint(evidence), "candidates": [
            {"id": c, "item_ids": EVENTS[c], "field": self.fields.get(c, 0), "event": f"Sự kiện {c}", "claims": found, "sponsored": False, "notes": "",
             "confidence": "thap" if c == "z" else "cao", "error": None} for c, found in by_candidate.items()]})
        fix = self.fix_error or {"stories": answers[1] if len(answers) > 1 else []}
        first = {"stories": answers[0]} if isinstance(answers[0], list) else answers[0]
        self.model = FakeLLM({"summarize": first, "summarize-fix": fix, "summarize-safe": self.safe})
        return summarize.run(WEEK, self.model)

    def test_draft_passes_build_issue(self):
        result = self.run_week([story(), story()])
        self.assertEqual([x["id"] for x in result["draft"]["stories"]], [1, 2])
        self.assertEqual(result["rejected"], [])
        self.assertEqual(self.model.names(), ["summarize"])
        self.assertTrue(any("2 tin" in w for w in result["warnings"]))

    def test_draft_is_sorted_by_number_of_sources_whatever_order_the_model_wrote_in(self):
        result = self.run_week([company_story(), story(), company_story(title="Mô hình khác")])
        self.assertEqual([(x["id"], x["title"]) for x in result["draft"]["stories"]],
                         [(1, "Tấn công mạng tăng vọt"), (2, "Mô hình mới"), (3, "Mô hình khác")])
        self.assertEqual([x["title"] for x in result["stories"]], ["Tấn công mạng tăng vọt", "Mô hình mới", "Mô hình khác"])
        self.assertEqual(result["sources"], [3, 1, 1])
        self.assertFalse(any("tin chính" in w for w in result["warnings"]))

    def test_model_is_given_events_with_their_source_counts_hottest_first(self):
        self.run_week([story()], claims=[CLAIMS["y:c1"], CLAIMS["x:c1"], CLAIMS["x:c2"]])
        prompt = self.model.asked[0]["user"]
        self.assertIn("Sự kiện x (3 nguồn đưa tin, ", prompt)
        self.assertIn("Sự kiện y (1 nguồn đưa tin, ", prompt)
        self.assertLess(prompt.index("Sự kiện x"), prompt.index("Sự kiện y"))

    def test_prompt_asks_for_no_recommendation_and_no_opinion(self):
        prompt = llm.load_prompt("summarize")
        for word in ("todo", "nên làm", "phải làm", "`lead`", "`why`", "Nhận định", "priority", "ưu tiên", "Hành động ngay", "Về FPT"):
            self.assertNotIn(word, prompt)
        self.assertIn("nguồn đưa tin", prompt)

    def test_model_only_sees_usable_claims(self):
        bad = made("x:c3", "Chuyện mâu thuẫn", "mau_thuan", ("d1", Q1))
        worse = made("x:c4", "Chuyện bịa", "khong_co_nguon")
        result = self.run_week([story(summary=[s("Chuyện.", "x:c4")])], claims=[*CLAIMS.values(), bad, worse])
        prompt = self.model.asked[0]["user"]
        self.assertIn("x:c1", prompt)
        for hidden in ("x:c3", "x:c4", "z:c1"):
            self.assertNotIn(hidden, prompt)
        self.assertIsNone(result["draft"])

    def test_model_is_told_whose_statement_a_quote_relays(self):
        relayed = made("x:c5", "Hãng nói mô hình nhanh hơn", "theo_cong_bo", ("d1", Q3))
        relayed["evidence"][0]["stated_by"] = "Acme"
        self.run_week([story()], claims=[*CLAIMS.values(), relayed])
        self.assertIn(f'Báo A (thuật lại lời Acme): "{Q3}"', self.model.asked[0]["user"])

    def test_bad_story_fixed_on_second_try(self):
        result = self.run_week([story(), story(title="Tăng 31 lần")], [story(title="Đã sửa")])
        self.assertEqual([x["title"] for x in result["draft"]["stories"]], ["Tấn công mạng tăng vọt", "Đã sửa"])
        self.assertEqual(self.model.names(), ["summarize", "summarize-fix"])
        self.assertIn("31 lần", self.model.asked[1]["user"])

    def test_bad_story_retried_once_then_left_out(self):
        wrong = story(title="Tăng 31 lần")
        result = self.run_week([wrong, story(), story()], [wrong])
        self.assertEqual([x["title"] for x in result["draft"]["stories"]], ["Tấn công mạng tăng vọt"] * 2)
        self.assertEqual([r["story"]["title"] for r in result["rejected"]], ["Tăng 31 lần"])
        self.assertIn("31 lần", result["rejected"][0]["problems"][0])

    def test_long_field_is_sent_back_once_and_the_shorter_version_is_used(self):
        wordy = "Tấn công mạng tăng vọt " * 4
        result = self.run_week([story(title=wordy), story()], [story(title="Đã gọn")])
        self.assertEqual([x["title"] for x in result["draft"]["stories"]], ["Đã gọn", "Tấn công mạng tăng vọt"])
        self.assertEqual(self.model.names(), ["summarize", "summarize-fix"])
        self.assertIn("title: dài 91 ký tự, tối đa 70", self.model.asked[1]["user"])
        self.assertFalse(any("dài" in w for w in result["warnings"]))

    def test_story_still_too_long_stays_in_the_draft_with_a_warning(self):
        wordy = story(title="Tấn công mạng tăng vọt " * 4)
        result = self.run_week([wordy, story()], [wordy])
        self.assertEqual(len(result["draft"]["stories"]), 2)
        self.assertEqual(result["rejected"], [])
        self.assertTrue(any("Tấn công mạng tăng vọt" in w and "title: dài" in w for w in result["warnings"]))

    def test_shortening_that_breaks_the_story_keeps_the_long_version(self):
        wordy = "Tấn công mạng tăng vọt " * 4
        result = self.run_week([story(title=wordy), story()], [story(title="Tăng 31 lần")])
        self.assertEqual([x["title"] for x in result["draft"]["stories"]], [wordy, "Tấn công mạng tăng vọt"])
        self.assertEqual(result["rejected"], [])
        self.assertTrue(any("title: dài" in w for w in result["warnings"]))

    def test_sentence_fields_are_measured_as_they_appear_in_the_draft(self):
        long_what = [s("Cuộc gọi tăng 3.000%. " * 10, "x:c1"), s("Công ty tuyển 500 kỹ sư. " * 10, "x:c2")]
        self.assertEqual(len(summarize.length_problems(story(what=long_what))), 1)
        self.assertEqual(summarize.length_problems(story()), [])

    def test_model_is_given_no_description_of_fpt_and_no_priority_levels(self):
        self.run_week([story()])
        for gone in ("Về FPT", "priority", "ưu tiên"):
            self.assertNotIn(gone, self.model.asked[0]["user"])
        self.assertFalse((llm.PROMPTS / "fpt_context.md").exists())

    def test_prompt_states_the_same_limits_as_the_code(self):
        prompt = llm.load_prompt("summarize")
        for name, limit in summarize.LIMITS.items():
            with self.subTest(name):
                self.assertRegex(prompt, rf"`{name}`[^`\n]*tối đa {limit} ký tự")

    def test_story_not_returned_on_second_try_is_kept_for_the_editor(self):
        result = self.run_week([story(), story(title="Tăng 31 lần")], [])
        self.assertEqual(len(result["rejected"]), 1)

    def test_failed_fix_call_keeps_the_good_stories(self):
        self.fix_error = llm.LLMError("mất mạng")
        result = self.run_week([story(), story(title="Tăng 31 lần")])
        self.assertEqual((len(result["draft"]["stories"]), len(result["rejected"])), (1, 1))
        self.assertTrue(any("mất mạng" in w for w in result["warnings"]))

    def test_refusal_is_retried_without_security_candidates(self):
        self.fields, self.safe = {"x": 1}, {"stories": [story(headline=s("Mô hình mới", "y:c1"), summary=[s("Mô hình mới ra mắt.", "y:c1")],
                                                        what=[s("Theo OpenAI, mô hình vượt mọi đối thủ.", "y:c1")], number=None)]}
        result = self.run_week(llm.Refused("Claude từ chối"))
        self.assertEqual(len(result["draft"]["stories"]), 1)
        self.assertNotIn("x:c1", self.model.asked[1]["user"])
        self.assertTrue(any("Sự kiện x" in w and "từ chối" in w for w in result["warnings"]))

    def test_failed_first_call_still_returns_a_result_for_the_report(self):
        result = self.run_week(llm.LLMError("mất mạng"))
        self.assertIsNone(result["draft"])
        self.assertTrue(any("mất mạng" in w for w in result["warnings"]))

    def test_budget_stop_is_raised(self):
        with self.assertRaises(llm.BudgetExceeded):
            self.run_week(llm.BudgetExceeded("hết tiền"))

    def test_old_verification_of_other_evidence_is_refused(self):
        self.run_week([story()])
        changed = store.load("evidence", WEEK)
        changed["candidates"][0]["docs"].reverse()
        store.save("evidence", WEEK, changed)
        with self.assertRaisesRegex(store.MissingFile, "run_week.py verify"):
            summarize.run(WEEK, self.model)

    def test_partial_verification_is_flagged(self):
        result = self.run_week([story()], complete=False)
        self.assertTrue(any("chưa kiểm chứng hết" in w for w in result["warnings"]))

    def test_nothing_usable_makes_no_draft_and_no_call(self):
        result = self.run_week([], claims=[CLAIMS["z:c1"]])
        self.assertIsNone(result["draft"])
        self.assertEqual(self.model.names(), [])


if __name__ == "__main__":
    unittest.main()
