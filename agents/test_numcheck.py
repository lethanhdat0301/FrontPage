"""Test cho numcheck.py. Chạy: python -m unittest discover agents"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numcheck  # noqa: E402


def num(value, unit=""):
    return numcheck.Num(Decimal(value), unit, "")


class ParseTest(unittest.TestCase):
    def test_reads_vietnamese_and_english_formats(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("tăng 3.000%", "vi"), [num(3000, "%")])
        self.assertEqual(parse("up 3,000 percent", "en"), [num(3000, "%")])
        self.assertEqual(parse("2 tỷ USD", "vi"), parse("$2 billion", "en"))
        self.assertEqual(parse("36,2 triệu người", "vi"), [num(36200000)])
        self.assertEqual(parse("Opus 5.6", "vi"), [num("5.6")])
        self.assertEqual(parse("dài 70m", "vi"), [num(70)])
        self.assertEqual(parse("năm nay, thứ hai", "vi"), [])

    def test_large_scales_and_points(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("5 nghìn tỷ đồng", "vi"), [num(5 * 10**12, "VND")])
        self.assertEqual(parse("$1.5 trillion", "en"), [num(15 * 10**11, "USD")])
        self.assertEqual(parse("2 điểm phần trăm", "vi"), [num(2, "pp")])
        self.assertEqual(parse("2 percentage points", "en"), [num(2, "pp")])

    def test_months(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("tháng ba", "vi"), [num(3, "month")])
        self.assertEqual(parse("on May 5", "en"), [num(5, "month"), num(5)])
        self.assertEqual(parse("they may leave", "en"), [])
        self.assertEqual(parse("6 tháng", "vi"), [num(6)])
        self.assertEqual(parse("24/12/2026", "vi"), [num(24), num(12, "month"), num(2026)])

    def test_numbers_written_in_words(self):
        parse = numcheck.parse_numbers
        for text, value in [("một tỷ", 10**9), ("năm triệu", 5 * 10**6), ("nửa tỷ người", 5 * 10**8), ("mười lăm", 15), ("mười một", 11),
                            ("hai mươi lăm", 25), ("năm mươi", 50), ("ba mươi mốt", 31), ("mười năm", 10), ("hai mươi", 20)]:
            with self.subTest(text):
                self.assertEqual(parse(text, "vi"), [num(value)])
        for text, value in [("a billion users", 10**9), ("half a billion users", 5 * 10**8), ("twenty-five firms", 25),
                            ("fifteen firms", 15), ("a hundred firms", 100), ("half-million users", 5 * 10**5)]:
            with self.subTest(text):
                self.assertEqual(parse(text, "en"), [num(value)])
        self.assertEqual(parse("một công ty trong năm nay", "vi"), [])
        self.assertEqual(parse("a firm", "en"), [])

    def test_other_dollars_are_not_us_dollars(self):
        parse = numcheck.parse_numbers
        for text, unit in [("NT$100 billion", "TWD"), ("HK$100 billion", "HKD"), ("S$100 billion", "SGD"), ("A$100 billion", "AUD"),
                           ("C$100 billion", "CAD"), ("R$100 billion", "BRL"), ("100 billion New Taiwan dollars", "TWD"),
                           ("US$100 billion", "USD"), ("100 billion U.S. dollars", "USD")]:
            with self.subTest(text):
                self.assertEqual(parse(text, "en"), [num(10**11, unit)])
        self.assertEqual(parse("100 tỷ đô la Đài Loan", "vi"), [num(10**11, "TWD")])
        self.assertEqual(parse("100 tỷ đô la Singapore", "vi"), [num(10**11, "SGD")])
        self.assertEqual(parse("100 tỷ đô la", "vi"), [num(10**11, "USD")])

    def test_detect_language(self):
        self.assertEqual(numcheck.detect_lang("Cuộc gọi tăng"), "vi")
        self.assertEqual(numcheck.detect_lang("Emergency calls rose"), "en")


class MissingTest(unittest.TestCase):
    def test_same_number_written_differently_is_supported(self):
        for text, quote in [("tăng 3.000%", "surged 3,000%"), ("2 tỷ USD", "$2B deal"), ("70 tỷ", "$70 billion"),
                            ("tháng 12", "in December"), ("24/12", "on December 24"), ("gấp đôi", "revenue doubled"),
                            ("hai tầng", "both stages"), ("một tỷ người dùng", "a billion users"),
                            ("nửa triệu máy", "half a million devices"), ("mười lăm công ty", "15 companies")]:
            with self.subTest(text):
                self.assertEqual(numcheck.missing_numbers(text, [(quote, "en")]), [])

    def test_vietnamese_quote(self):
        self.assertEqual(numcheck.missing_numbers("29,2 triệu tỷ", [("đạt 29,2 triệu tỷ đồng", "vi")]), [])

    def test_computed_or_changed_number_is_reported(self):
        for text, quote in [("31 lần", "surged 3,000%"), ("tăng 3.000 lần", "surged 3,000%"),
                            ("70 tỷ đồng", "$70 billion"), ("khoảng 3.000", "2,987 calls"),
                            ("gấp đôi", "rose 100%"), ("sáu lỗ hổng", "several flaws"), ("tăng 3%", "surged 3,000%"),
                            ("3.000 cuộc", "surged 3,000%"), ("100 tỷ USD", "NT$100 billion"),
                            ("100 đô la", "S$100"), ("một tỷ USD", "$900 million"), ("nửa tỷ người", "300 million users"),
                            ("mười lăm công ty", "ten companies"), ("20 công ty", "twenty-five companies")]:
            with self.subTest(text):
                self.assertEqual(len(numcheck.missing_numbers(text, [(quote, "en")])), 1)

    def test_reports_readable_token(self):
        self.assertEqual(numcheck.missing_numbers("Cuộc gọi tăng 31 lần.", [("rose 3,000%", "en")]), ["31 lần"])


if __name__ == "__main__":
    unittest.main()
