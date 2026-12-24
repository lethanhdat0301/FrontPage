"""Test cho numcheck.py. Chạy: python -m unittest discover agents"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numcheck  # noqa: E402


def num(value, unit=""):
    return numcheck.Num(Decimal(value), unit, "")


class JapaneseQuoteTest(unittest.TestCase):
    """Câu trích tiếng Nhật, tiếng Trung: số đi liền với 万, 億, 月, 円. Lỗi báo nhầm của lần chạy thứ ba, tin Sompo Japan."""
    QUOTE = "スカラコミュニケーションズを巡っては、10月にもFAQシステム「i-ask」が不正アクセスを受け、損保ジャパンは約6万件の顧客情報が漏えいした可能性を公表していた。"

    def missing(self, text, quote=QUOTE):
        return numcheck.missing_numbers(text, [(quote, "en")])

    def test_month_and_ten_thousands_in_the_real_quote(self):
        self.assertEqual(self.missing("Trước đó, vào tháng 10, khoảng 60.000 dữ liệu khách hàng có thể đã bị rò rỉ."), [])

    def test_wrong_numbers_against_the_same_quote_stay_caught(self):
        for text in ("khoảng 6 khách hàng", "khoảng 600.000 dữ liệu", "vào tháng 11", "ngày 10"):
            with self.subTest(text):
                self.assertTrue(self.missing(text))

    def test_reads_scales_units_and_fullwidth_digits(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("最大約2,757万件", "en"), [num(27570000)])
        self.assertEqual(parse("1億2000万円を投資", "en"), [num(120000000, "JPY")])
        self.assertEqual(parse("10億ドル規模", "en"), [num(10**9, "USD")])
        self.assertEqual(parse("3千万人", "en"), [num(30000000)])
        self.assertEqual(parse("１２月２１日に発表", "en"), [num(12, "month"), num(21)])
        self.assertEqual(parse("前年比3.5％増、約3倍", "en"), [num("3.5", "%"), num(3, "x")])
        self.assertEqual(parse("2026年に5G基地局を300局", "en"), [num(2026), num(300)])
        self.assertEqual(parse("投资50亿元，增长12%", "en"), [num(5 * 10**9, "CNY"), num(12, "%")])

    def test_text_without_cjk_is_read_as_before(self):
        self.assertEqual(numcheck.parse_numbers("up 3,000 percent in 2026", "en"), [num(3000, "%"), num(2026)])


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

    def test_date_after_a_word_is_still_a_date(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("Ngày 30/11, Anthropic công bố", "vi"), [num(30), num(11, "month")])
        self.assertEqual(parse("hạn chót là ngày 15/3/2027", "vi"), [num(15), num(3, "month"), num(2027)])

    def test_short_scale_before_a_hyphenated_word(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("a 284B-parameter model", "en"), [num(284 * 10**9)])
        self.assertEqual(parse("a 256K-context stack", "en"), [num(256000)])
        self.assertEqual(parse("3M's revenue", "en"), [num(3)])

    def test_digits_inside_a_name_are_not_numbers(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("hồ sơ của W3C và IPv6", "vi"), [])
        self.assertEqual(parse("revenue in Q3 rose", "en"), [num(3)])
        self.assertEqual(parse("guidance for FY2027", "en"), [num(2027)])
        self.assertEqual(parse("USD2 billion", "en"), [num(2 * 10**9, "USD")])
        self.assertEqual(parse("COVID-19", "en"), [num(19)])
        self.assertEqual(parse("mạng 5G và màn hình 3D", "vi"), [])
        self.assertEqual(parse("gói data 5GB, 15G", "vi"), [num(5), num(15)])

    def test_attempts_are_counted_not_multiplied(self):
        parse = numcheck.parse_numbers
        self.assertEqual(parse("10 lần thử mỗi tác vụ", "vi"), [num(10, "lần")])
        self.assertEqual(parse("nhanh hơn khoảng 10 lần", "vi"), [num(10, "x")])
        self.assertEqual(parse("tăng 10 lần", "vi"), [num(10, "x")])
        self.assertEqual(parse(r"up to 30$\times$ speedups", "en"), [num(30, "x")])
        self.assertEqual(parse("up to 30× faster", "en"), [num(30, "x")])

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

    def test_false_alarms_from_the_first_real_run(self):
        for text, quote in [
                ("Ngày 30/11, Anthropic công bố một tấn công", "On Nov. 30, Anthropic published a theoretical quantum attack"),
                ("NSA ngày 2/12 và NIST ngày 3/12 đều kêu gọi", "the NSA on Dec. 2 and NIST on Dec. 3 both urged faster migration"),
                ("Chrome đặt mốc là ngày 15/3/2027", "Chrome has already set one for March 15, 2027."),
                ("bản 26.0.8 và 25.0.15 vào ngày 28/12, lúc 23:00 UTC", "versions 26.0.8 and 25.0.15 on December 28 at 23:00 UTC"),
                ("mô hình Mixture-of-Experts 284B tham số", "a 284B-parameter Mixture-of-Experts model"),
                ("hệ thống ngữ cảnh 256K", "supported by a 256K-context multimodal stack"),
                ("hoàn tất trong quý 3 năm tài chính 2027", "expected to close in the third quarter of fiscal year 2027"),
                ("chưng cất từ hai mô hình thầy", "followed by dual-teacher offline distillation"),
                ("với 53/60 lần thử trên robot thật", "for agentic sim-to-real (53/60 real trials)"),
                ("đạt 60,0% với 10 lần thử mỗi tác vụ", "(60.0% over 10 trials/task; 54.0% on five unseen tasks)"),
                ("tăng tốc tới 30 lần so với bản gốc", r"delivers up to 30$\times$ end-to-end speedups"),
                ("hồ sơ thành viên của W3C bị coi là đã lộ", "internal databases containing member records were exposed")]:
            with self.subTest(text):
                self.assertEqual(numcheck.missing_numbers(text, [(quote, "en")]), [])

    def test_false_alarms_from_the_second_real_run(self):
        for text, quote, lang in [
                ("Sáng 21/12, tổ hợp G-Campus được khởi công", "Sáng 21.12, Tổ hợp Trung tâm nghiên cứu (G-Campus) được khởi công", "vi"),
                ("kích hoạt từ ngày 2/12/2026 đến 15/2/2027", "diễn ra từ ngày 2.12.2026 - 15.2.2027 sẽ được tặng gói data", "vi"),
                ("Thiết bị mạng 5G của Việt Nam đã có đơn hàng từ Ấn Độ", "đồng thời có đơn hàng từ Ấn Độ, Mỹ", "vi"),
                ("METR đã công bố hai báo cáo mới", "according to a new pair of reports from the nonprofit", "en"),
                ("bị đánh cắp từ cả hai đợt tấn công", "No stolen secret has been confirmed from either wave.", "en"),
                ("vòng lặp tự cải thiện đệ quy ba động cơ", "a tri-engine recursive self-improvement loop", "en"),
                ("một tỷ lệ thắng Pareto dựa trên năm bài kiểm tra", "a strict Pareto win rate built on five representative tests", "en"),
                ("mô phỏng 861 lần tác nhân AI tìm cách thoát, trong đó 85% không bị chặn",
                 "it simulated 861 attempts by AI agents to escape, and 85% were not blocked", "en"),
                ("mô hình được gọi 3 lần mỗi lượt", "the model is called 3 times per turn", "en")]:
            with self.subTest(text):
                self.assertEqual(numcheck.missing_numbers(text, [(quote, lang)]), [])

    def test_real_catches_from_the_second_real_run_stay_caught(self):
        for text, quote, lang in [
                ("các expert mà hai mô hình dùng chung", "on their overlapping routed experts for that prompt", "en"),
                ("ngày 21/12", "bản cập nhật 21.13 đã phát hành", "vi"),
                ("ngày 21/12", "released version 21.12 on Monday", "en"),
                ("một tỷ người dùng", "a million users", "en"),
                ("nhanh hơn 30 lần", "tested on 30 machines", "en"),
                ("mạng 5G phủ 63 tỉnh", "mạng 5G đã phủ nhiều tỉnh", "vi")]:
            with self.subTest(text):
                self.assertTrue(numcheck.missing_numbers(text, [(quote, lang)]))

    def test_dotted_date_is_only_read_in_a_quote(self):
        self.assertEqual(numcheck.parse_numbers("bản 5.12", "vi"), [num("5.12")])
        self.assertEqual(numcheck.parse_numbers("Sáng 21.12", "vi", quoted=True), [num("21.12"), num(21), num(12, "month")])

    def test_real_catches_from_the_first_real_run_stay_caught(self):
        for text, quote in [
                ("nghiên cứu dùng GPT-6.3 Astra mới dừng ở mức lý thuyết", "the research is theoretical for now"),
                ("INTELLECT-4 đứng đầu chung cuộc", "ranks first overall among six evaluated models"),
                ("Chip trong Atlas 950 dùng quy trình cũ", "the Ascend chips inside are made using an older process"),
                ("hai công ty mở rộng hợp tác", "the companies agreed to expand the partnership"),
                ("tăng 10 lần", "measured over 10 trials"),
                ("ngày 30/11", "30 people from 11 firms")]:
            with self.subTest(text):
                self.assertEqual(len(numcheck.missing_numbers(text, [(quote, "en")])), 1)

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
