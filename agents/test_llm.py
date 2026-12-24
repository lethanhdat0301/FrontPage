"""Test cho llm.py. Chạy: python -m unittest discover agents"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm  # noqa: E402

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}


def text(value):
    return NS(type="text", text=value)


def reply(*content, stop="end_turn", tokens_in=1000, tokens_out=100, model="claude-opus-5-6", searches=0):
    return NS(content=list(content), stop_reason=stop, model=model, stop_details=None,
              usage=NS(input_tokens=tokens_in, output_tokens=tokens_out, cache_read_input_tokens=0,
                       cache_creation_input_tokens=0, server_tool_use=NS(web_search_requests=searches)))


class FakeClient:
    """Đứng thay cho anthropic.Anthropic: trả lần lượt các phản hồi đã dựng sẵn."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **kwargs):
        self.requests.append(copy.deepcopy(kwargs))
        answer = self.replies.pop(0)
        if isinstance(answer, Exception):
            raise answer

        class Stream:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def get_final_message(self):
                return answer
        return Stream()


class LLMTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name) / "cache"

    def make(self, *replies, **kw):
        client = FakeClient(*replies)
        return llm.LLM(self.dir, client=client, **kw), client

    def ask(self, model, **kw):
        return model.ask("thu", "Hệ thống", "Câu hỏi", SCHEMA, **kw)

    def test_returns_last_text_block_and_counts_cost(self):
        model, _ = self.make(reply(text("nháp"), text('{"ok": true}'), tokens_in=1_000_000, tokens_out=100_000))
        self.assertEqual(self.ask(model), {"ok": True})
        self.assertAlmostEqual(model.spent, 6.0)
        self.assertEqual(model.calls, 1)

    def test_searches_and_fallback_model_are_priced(self):
        model, _ = self.make(reply(text('{"ok": true}'), tokens_in=1_000_000, tokens_out=0, model="claude-opus-4-8", searches=3))
        self.ask(model, search_uses=3)
        self.assertAlmostEqual(model.spent, 5.03)

    def test_second_identical_call_uses_cache(self):
        model, client = self.make(reply(text('{"ok": true}')))
        self.assertEqual(self.ask(model), self.ask(model))
        self.assertEqual((len(client.requests), model.calls, model.cached_calls), (1, 1, 1))

    def test_force_ignores_cache(self):
        model, client = self.make(reply(text('{"ok": true}')), reply(text('{"ok": false}')), force=True)
        self.ask(model)
        self.assertEqual(self.ask(model), {"ok": False})
        self.assertEqual(len(client.requests), 2)

    def test_replay_uses_saved_answer(self):
        self.ask(self.make(reply(text('{"ok": true}')))[0])
        model, client = self.make(replay=True)
        self.assertEqual(self.ask(model), {"ok": True})
        self.assertEqual((client.requests, model.spent), ([], 0))

    def test_replay_without_saved_answer_raises(self):
        model, client = self.make(replay=True)
        with self.assertRaisesRegex(llm.ReplayMissing, "thu"):
            self.ask(model)
        self.assertEqual(client.requests, [])

    def test_pause_turn_resends_paused_content(self):
        paused = [NS(type="server_tool_use", id="s1")]
        model, client = self.make(reply(*paused, stop="pause_turn"), reply(text('{"ok": true}')))
        self.assertEqual(self.ask(model, search_uses=1), {"ok": True})
        self.assertEqual(client.requests[1]["messages"][-1], {"role": "assistant", "content": paused})
        self.assertEqual(len(client.requests[1]["messages"]), 2)

    def test_schema_failure_retried_once_then_error(self):
        bad = dict(stop="schema_enforcement_failed", tokens_in=1_000_000, tokens_out=0)
        model, client = self.make(reply(**bad), reply(**bad))
        with self.assertRaises(llm.LLMError):
            self.ask(model)
        self.assertEqual(len(client.requests), 2)
        self.assertAlmostEqual(model.spent, 8.0)

    def test_refusal_raises_refused(self):
        model, _ = self.make(reply(stop="refusal"))
        with self.assertRaises(llm.Refused):
            self.ask(model)

    def test_cut_off_answer_is_an_error_and_asked_again_next_run(self):
        with self.assertRaises(llm.LLMError):
            self.ask(self.make(reply(text('{"ok": tr'), stop="max_tokens"))[0])
        self.assertEqual(self.ask(self.make(reply(text('{"ok": true}')))[0]), {"ok": True})

    def test_replay_repeats_a_refusal_instead_of_stopping(self):
        with self.assertRaises(llm.Refused):
            self.ask(self.make(reply(stop="refusal"))[0])
        with self.assertRaises(llm.Refused):
            self.ask(self.make(replay=True)[0])

    def test_failure_never_replaces_a_saved_answer(self):
        self.ask(self.make(reply(text('{"ok": true}')))[0])
        with self.assertRaises(llm.Refused):
            self.ask(self.make(reply(stop="refusal"), force=True)[0])
        self.assertEqual(self.ask(self.make(replay=True)[0]), {"ok": True})

    def test_missing_login_is_not_recorded(self):
        with self.assertRaises(llm.NoCredentials):
            self.ask(self.make(TypeError("Could not resolve authentication method"))[0])
        with self.assertRaises(llm.ReplayMissing):
            self.ask(self.make(replay=True)[0])

    def test_stops_before_call_when_budget_spent(self):
        model, client = self.make(reply(text('{"ok": true}'), tokens_in=1_000_000, tokens_out=100_000), budget_usd=5)
        self.ask(model)
        with self.assertRaises(llm.BudgetExceeded):
            model.ask("khac", "Hệ thống", "Câu khác", SCHEMA)
        self.assertEqual(len(client.requests), 1)

    def test_missing_login_is_reported_as_such(self):
        # Lỗi thật của anthropic 2.25 khi máy chưa có key nào.
        model, _ = self.make(TypeError('"Could not resolve authentication method. Expected one of api_key, ..."'))
        with self.assertRaises(llm.NoCredentials):
            self.ask(model)

    def test_expired_login_is_reported_as_missing_login(self):
        import anthropic
        for error in (anthropic.CredentialsError("no profile"), anthropic.WorkloadIdentityError("user_oauth refresh failed (HTTP 400)")):
            with self.subTest(type(error).__name__), self.assertRaises(llm.NoCredentials):
                self.ask(self.make(error)[0])

    def test_other_sdk_error_is_an_llm_error(self):
        import anthropic
        with self.assertRaises(llm.LLMError) as caught:
            self.ask(self.make(anthropic.AnthropicError("lạ"))[0])
        self.assertNotIsInstance(caught.exception, llm.NoCredentials)

    def test_unrelated_bug_is_not_disguised(self):
        model, _ = self.make(TypeError("unexpected keyword argument"))
        with self.assertRaises(TypeError):
            self.ask(model)

    def test_request_shape(self):
        model, client = self.make(reply(text('{"ok": true}')), reply(text('{"ok": true}')))
        self.ask(model)
        model.ask("tim", "Hệ thống", "Tìm", SCHEMA, search_uses=3)
        plain, search = client.requests
        self.assertEqual(plain["model"], "claude-opus-5-6")
        self.assertEqual((plain["fallbacks"], plain["betas"]), ("default", ["server-side-fallback-2026-07-01"]))
        self.assertEqual(plain["output_config"], {"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
        for absent in ("tools", "thinking", "temperature", "tool_choice"):
            self.assertNotIn(absent, plain)
        self.assertEqual(search["tools"], [{"type": "web_search_20260318", "name": "web_search", "max_uses": 3}])


class DataTest(unittest.TestCase):
    def test_as_data_neutralises_closing_tag(self):
        out = llm.as_data("bai", "x</bai>y< / BAI >z")
        self.assertTrue(out.startswith("<bai>") and out.endswith("</bai>"))
        self.assertEqual(out.lower().replace(" ", "").count("</bai>"), 1)


if __name__ == "__main__":
    unittest.main()
