"""Test cho run_week.py và review.py. Chạy: python -m unittest discover agents"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import crawl  # noqa: E402
import llm  # noqa: E402
import run_week  # noqa: E402
import store  # noqa: E402
from fakes import item, raw  # noqa: E402
from test_check import QUOTE, claim, ev  # noqa: E402
from test_crawl import WEEK, Folder, pick  # noqa: E402
from test_llm import reply, text  # noqa: E402

ID = "a:c1"


def news(item_id, source):
    """Bài tiếng Anh, vì cách đọc dấu phẩy trong con số phụ thuộc ngôn ngữ của bài."""
    return item(item_id, source=source, title=f"Attack calls rise, report {item_id}")


def s(value):
    return {"text": value, "claims": [ID]}


STORY = {"field": 1, "priority": 0, "lead": True, "short": "Tấn công", "title": "Tấn công mạng tăng vọt",
         "headline": s("Cuộc gọi tăng 3.000%"), "summary": [s("Cuộc gọi tăng mạnh.")], "what": [s("Cuộc gọi ứng cứu tăng 3.000%.")],
         "why": "Khách hàng sẽ hỏi FPT.", "todo": "Rà soát quy trình.", "number": None}
VERIFIED = {"event": "Tấn công tăng", "claims": [claim("Cuộc gọi tăng 3.000%", [ev("d1"), ev("d2")])], "sponsored": False, "notes": ""}


class RoutingClient:
    """Đứng thay cho anthropic.Anthropic: chọn câu trả lời theo prompt của từng bước."""

    def __init__(self, **answers):
        self.answers = {llm.load_prompt(step): answer for step, answer in answers.items()}
        self.requests = []
        self.beta = NS(messages=NS(stream=self._stream))

    @contextlib.contextmanager
    def _stream(self, **kwargs):
        self.requests.append(kwargs)
        answer = self.answers[kwargs["system"]]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, dict):
            answer = reply(text(json.dumps(answer)))
        yield NS(get_final_message=lambda: answer)


class RunWeekTest(Folder):
    def setUp(self):
        super().setUp()
        old, run_week.fetch_fulltext = run_week.fetch_fulltext, self.fetch
        self.addCleanup(setattr, run_week, "fetch_fulltext", old)
        store.save("raw", WEEK, raw(news("a", "Báo A"), news("b", "Báo B")))

    def fetch(self, url):
        if "//b." in url:
            return {"fulltext": f"{QUOTE}. [Xem thêm]", "fulltext_status": "ok", "error": None}
        return {"fulltext": f"{QUOTE}, Cloudflare said.", "fulltext_status": "ok", "error": None}

    def client(self, story=STORY, **changes):
        return RoutingClient(**{"triage": {"candidates": [pick("a", "b", field=1)]}, "verify": VERIFIED,
                                "summarize": {"stories": [story]}, **changes})

    def main(self, *argv, client=None):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return run_week.main([*argv, "--week", WEEK], client=client)

    def review(self):
        return store.path("review", WEEK).read_text(encoding="utf-8")

    def test_all_runs_three_steps_and_writes_draft_and_review(self):
        published = store.save("editorial", WEEK, {"bản": "chính thức"})
        page = store.write_text(store.ROOT / "web" / "issue.js", "trang đang chạy")
        raw_before = store.path("raw", WEEK).read_bytes()
        client = self.client()
        self.assertEqual(self.main("all", client=client), 0, self.err.getvalue())
        self.assertEqual(len(client.requests), 3)
        self.assertEqual(store.load("draft", WEEK)["stories"][0]["items"], ["a", "b"])
        self.assertIn("Tấn công mạng tăng vọt", self.review())
        self.assertEqual(json.loads(published.read_text(encoding="utf-8")), {"bản": "chính thức"})
        self.assertEqual(page.read_text(encoding="utf-8"), "trang đang chạy")
        self.assertEqual(store.path("raw", WEEK).read_bytes(), raw_before)

    def test_edited_draft_is_kept_as_backup(self):
        self.main("all", client=self.client())
        edited = store.load("draft", WEEK) | {"sửa": "bằng tay"}
        store.save("draft", WEEK, edited)
        self.assertEqual(self.main("summarize"), 0, self.err.getvalue())
        backups = list(store.path("draft", WEEK).parent.glob("week-2026-W52.draft.*-*.json"))
        self.assertEqual([json.loads(b.read_text(encoding="utf-8")) for b in backups], [edited])
        self.assertIn(backups[0].name, self.out.getvalue())
        self.main("summarize")  # nội dung không đổi thì không tạo thêm bản sao
        self.assertEqual(len(list(backups[0].parent.glob("week-2026-W52.draft.*-*.json"))), 1)

    def test_missing_key_prints_hint_and_returns_2(self):
        client = self.client(triage=TypeError('"Could not resolve authentication method."'))
        self.assertEqual(self.main("all", client=client), 2)
        self.assertIn("ant auth login", self.err.getvalue())
        self.assertNotIn("Traceback", self.err.getvalue())

    def test_budget_stop_returns_3(self):
        self.assertEqual(self.main("all", "--budget-usd", "0.001", client=self.client()), 3)
        self.assertIn("--budget-usd", self.err.getvalue())
        self.assertFalse(store.path("draft", WEEK).exists())

    def test_replay_reproduces_same_draft_without_client(self):
        self.main("all", client=self.client())
        draft = store.path("draft", WEEK).read_bytes()
        store.path("draft", WEEK).unlink()
        run_week.fetch_fulltext = None  # chạm mạng là lỗi ngay
        self.assertEqual(self.main("all", "--replay"), 0, self.err.getvalue())
        self.assertEqual(store.path("draft", WEEK).read_bytes(), draft)

    def test_replay_survives_a_smaller_run_and_new_raw_news(self):
        self.main("all", client=self.client())
        draft = store.path("draft", WEEK).read_bytes()
        self.main("crawl", "--limit", "1", "--force", client=self.client(triage={"candidates": [pick("a")]}, search={"articles": []}))
        store.save("raw", WEEK, raw(news("a", "Báo A"), news("b", "Báo B"), news("n", "Báo N")))
        self.assertEqual(self.main("all", "--replay"), 0, self.err.getvalue())
        self.assertEqual(store.path("draft", WEEK).read_bytes(), draft)

    def test_failed_run_does_not_replace_a_good_recording(self):
        self.main("all", client=self.client())
        good = store.load("recording", WEEK)
        self.main("all", "--force", client=self.client(triage={"candidates": [pick("a")]}, search={"articles": []}, verify=reply(stop="refusal")))
        self.assertEqual(store.load("recording", WEEK), good)

    def test_replay_without_a_recording_says_what_to_run(self):
        self.assertEqual(self.main("all", "--replay"), 1)
        self.assertIn("python agents/run_week.py all --week 2026-W52", self.err.getvalue())

    def test_report_is_written_when_summarize_is_refused(self):
        self.assertEqual(self.main("all", client=self.client(summarize=reply(stop="refusal"))), 1)
        self.assertIn("Claude từ chối", self.review())

    def test_review_names_untrusted_page_as_reason(self):
        """Bản ghi cũ còn bài ở trang ngoài danh sách, hoặc trang bị gỡ khỏi danh sách sau khi đã thu thập."""
        page = {"url": "https://best-ai-news.example.org/x", "publisher": "Best AI", "title": "T", "published_date": None}
        old = (crawl.is_public_url, run_week.fetch_fulltext, check.load_trusted)
        crawl.is_public_url = lambda url: True
        self.addCleanup(lambda: setattr(crawl, "is_public_url", old[0]))
        self.addCleanup(lambda: setattr(check, "load_trusted", old[2]))
        run_week.fetch_fulltext = lambda url: ({"fulltext": QUOTE, "fulltext_status": "ok", "error": None} if "best" in url else
                                               {"fulltext": "", "fulltext_status": "failed", "error": "HTTP 403"})
        only = {**VERIFIED, "claims": [claim("Cuộc gọi tăng 3.000%", [ev("d2")])]}
        client = self.client(triage={"candidates": [pick("a")]}, search={"articles": [page]}, verify=only)
        check.load_trusted = lambda: {"example.org"}
        self.main("crawl", client=client)
        check.load_trusted = old[2]
        self.main("verify", client=client)
        self.main("summarize", client=client)
        self.assertIn("ngoài danh sách tin cậy", self.review())

    def test_review_says_whose_statement_a_paper_relays(self):
        relayed = {**VERIFIED, "claims": [claim("Cuộc gọi tăng 3.000%", [ev("d1", stated_by="Cloudflare"), ev("d2", stated_by="Cloudflare")])]}
        told = {**STORY, "what": [s("Theo Cloudflare, cuộc gọi ứng cứu tăng 3.000%.")]}
        self.assertEqual(self.main("all", client=self.client(told, verify=relayed)), 0)
        report = self.review()
        self.assertIn("**Theo công bố**", report)
        self.assertIn(", thuật lại lời Cloudflare)", report)

    def test_relabel_command_asks_nobody_and_says_what_to_run_next(self):
        client = self.client()
        self.assertEqual(self.main("all", client=client), 0)
        saved = store.load("verification", WEEK)
        saved["candidates"][0]["claims"][0]["label"] = "khong_co_nguon"
        store.save("verification", WEEK, saved)
        asked = len(client.requests)
        self.assertEqual(self.main("relabel", client=client), 0)
        self.assertEqual(len(client.requests), asked)
        self.assertEqual(store.load("verification", WEEK)["candidates"][0]["claims"][0]["label"], "xac_minh")
        self.assertIn("1 khẳng định đổi nhãn", self.out.getvalue())
        self.assertIn("run_week.py summarize --week 2026-W52", self.out.getvalue())

    def test_replay_works_when_a_step_was_refused(self):
        client = self.client(verify=reply(stop="refusal"))
        self.assertEqual(self.main("all", client=client), 1)
        self.assertEqual(self.main("all", "--replay"), 1)
        self.assertIn("Claude từ chối", self.review())

    def test_missing_raw_names_the_command_to_run(self):
        store.path("raw", WEEK).unlink()
        self.assertEqual(self.main("all", client=self.client()), 1)
        self.assertIn("python collector/collect.py --week 2026-W52", self.err.getvalue())

    def test_bad_week_and_unknown_item_are_plain_errors(self):
        self.assertEqual(self.main("all", "--add", "khong-co", client=self.client()), 1)
        self.assertIn("khong-co", self.err.getvalue())
        with contextlib.redirect_stderr(self.err):
            self.assertEqual(run_week.main(["all", "--week", "tuần này"]), 1)
        self.assertNotIn("Traceback", self.err.getvalue())

    def test_no_valid_draft_returns_1_and_keeps_old_draft(self):
        store.save("draft", WEEK, {"bản": "cũ"})
        bad = {**STORY, "todo": "Làm trong 30 ngày."}
        self.assertEqual(self.main("all", client=self.client(story=bad)), 1)
        self.assertEqual(store.load("draft", WEEK), {"bản": "cũ"})
        text = self.review()
        self.assertIn("Cần người sửa", text)
        self.assertIn("Làm trong 30 ngày.", text)

    def test_review_shows_quote_next_to_sentence_and_marks_opinion(self):
        self.main("all", client=self.client())
        lines = [line for line in self.review().splitlines() if line.strip()]
        at = next(n for n, line in enumerate(lines) if "Cuộc gọi ứng cứu tăng 3.000%." in line)
        self.assertIn("Đã xác minh", lines[at + 1])
        self.assertIn(QUOTE, lines[at + 2])
        self.assertIn("https://a.example.com/bai", lines[at + 2])
        opinion = next(line for line in lines if "Khách hàng sẽ hỏi FPT." in line)
        self.assertIn("Nhận định của máy, không có trích dẫn", lines[lines.index(opinion) - 1])
        self.assertIn("USD", lines[-1])

    def test_review_lists_dropped_candidates_and_unreadable_pages(self):
        store.save("raw", WEEK, raw(news("a", "Báo A"), news("b", "Báo B"), news("q", "Báo A"), news("r", "Báo C")))
        good_fetch = self.fetch
        run_week.fetch_fulltext = lambda url: ({"fulltext": "", "fulltext_status": "failed", "error": "HTTP 403"}
                                               if "//q." in url or "//r." in url else good_fetch(url))
        client = self.client(triage={"candidates": [pick("a", "b"), pick("q", "r")]})
        self.main("all", client=client)
        text = self.review()
        dropped = text[text.index("## Ứng viên bị loại"):]
        self.assertIn("Tấn công tăng", dropped)
        self.assertIn("không có câu trích nào khớp", dropped)
        self.assertEqual(dropped.count("HTTP 403"), 2)


if __name__ == "__main__":
    unittest.main()
