"""Test cho review.py. Chạy: python -m unittest discover agents"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review  # noqa: E402
from test_check import QUOTE, doc  # noqa: E402


class EvidenceLineTest(unittest.TestCase):
    def lines(self, **kw):
        claims = {"a:c1": {"id": "a:c1", "label": "theo_cong_bo", "text": "Khẳng định", "evidence": [{"doc_id": "d1", "quote": QUOTE}]}}
        return "\n".join(review._evidence(["a:c1"], claims, {"a:d1": doc("d1", "Simon Willison", **kw)}))

    def test_quote_from_a_newsletter_or_community_page_is_marked(self):
        self.assertIn("nguồn hạng E, chỉ nên dùng để phát hiện tin)", self.lines(rank="E"))

    def test_other_ranks_are_not_marked(self):
        for rank in ("A", "C", "D", "?"):
            self.assertNotIn("hạng E", self.lines(rank=rank))


if __name__ == "__main__":
    unittest.main()
