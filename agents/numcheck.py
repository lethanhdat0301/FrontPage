"""Đọc con số trong tiếng Việt và tiếng Anh, tìm số trong bản nháp không có trong câu trích.

Quy tắc của bản tin: chỉ dùng số trích nguyên văn, cấm số tính ra. Được đổi cách viết của cùng một số
("$2 billion" thành "2 tỷ USD"), không được đổi giá trị hay đơn vị ("3.000%" thành "31 lần").

Khi không chắc, module này nghiêng về phía báo thiếu nguồn: báo nhầm thì người duyệt mất vài giây,
bỏ sót thì một con số bịa lên trang.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Num:
    value: Decimal
    unit: str  # "", "%", "pp" (điểm phần trăm), "x" (gấp mấy lần), "lần" (chưa rõ là đếm hay gấp), "month", hoặc mã tiền tệ
    raw: str = field(compare=False)


CURRENCIES = {"USD", "VND", "EUR", "JPY", "CNY", "KRW", "GBP", "TWD", "HKD", "SGD", "AUD", "CAD", "BRL"}

# "một" và "năm" đứng riêng bị bỏ qua vì trùng với mạo từ và "năm 2026". Trước "tỷ", "triệu" thì chúng là số.
WORDS = {
    "vi": {"một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5, "sáu": 6, "bảy": 7, "tám": 8,
           "chín": 9, "mười": 10, "nửa": "0.5"},
    "en": {"one": 1, "two": 2, "both": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
           "seventeen": 17, "eighteen": 18, "nineteen": 19, "a": 1, "an": 1, "half": "0.5", "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
           "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
           # Bài tiếng Anh viết "third quarter", "dual-teacher" ở chỗ bản tiếng Việt viết "quý 3", "hai mô hình thầy".
           # "a pair of reports", "either wave", "tri-engine" là chỗ bản tiếng Việt viết "hai báo cáo", "cả hai đợt", "ba động cơ".
           "pair": 2, "either": 2, "couple": 2, "twin": 2, "tri": 3,
           "dual": 2, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
           "ninth": 9, "tenth": 10},
}
MULTIPLES = {
    "vi": {"gấp đôi": "2", "gấp ba": "3", "một nửa": "0.5", "phân nửa": "0.5"},
    "en": {"double": "2", "doubled": "2", "doubles": "2", "doubling": "2", "twice": "2", "twofold": "2",
           "triple": "3", "tripled": "3", "triples": "3", "tripling": "3", "threefold": "3",
           "half": "0.5", "halved": "0.5"},
}
SCALES = {"trăm": 10**2, "hundred": 10**2, "nghìn": 10**3, "ngàn": 10**3, "thousand": 10**3,
          "triệu": 10**6, "million": 10**6, "mn": 10**6, "tỷ": 10**9, "tỉ": 10**9, "billion": 10**9, "bn": 10**9,
          "trillion": 10**12, "tn": 10**12}
SHORT_SCALES = {"k": 10**3, "m": 10**6, "b": 10**9}
VI_MONTHS = {"giêng": 1, "hai": 2, "ba": 3, "tư": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9,
             "mười một": 11, "mười hai": 12, "mười": 10, "chạp": 12}
EN_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
CURRENCY_SIGNS = {"nt$": "TWD", "hk$": "HKD", "s$": "SGD", "a$": "AUD", "c$": "CAD", "r$": "BRL", "us$": "USD", "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "¥": "JPY", "₩": "KRW"}

UNITS = [  # xét theo thứ tự, mẫu dài đứng trước
    ("pp", r"điểm phần trăm|điểm\s*%|percentage points?"),
    ("%", r"%|phần trăm|percent\b|per cent\b|pct\b"),
    ("x", r"lần\b|times\b|fold\b|(?<=\d)x\b|×|\$?\\times\$?"),
    ("TWD", r"twd\b|(?:tân )?đài tệ\b|đô la đài loan\b|(?:new )?taiwan(?:ese)? dollars?\b"),
    ("HKD", r"hkd\b|đô la (?:hồng kông|hong kong)\b|hong kong dollars?\b"),
    ("SGD", r"sgd\b|đô la (?:singapore|sing)\b|singapore dollars?\b"),
    ("AUD", r"aud\b|đô la (?:úc|australia)\b|australian dollars?\b"),
    ("CAD", r"cad\b|đô la canada\b|canadian dollars?\b"),
    ("BRL", r"brl\b|(?:brazilian )?reais\b"),
    ("USD", r"usd\b|đô la\b|đô\b(?!\s*thị)|(?:us |u\.s\. )?dollars?\b"),
    ("VND", r"vnđ\b|vnd\b|đồng\b(?!\s*(?:nghiệp|hồ|thời|minh|loạt|đội|bộ|sáng))"),
    ("EUR", r"eur\b|euros?\b"),
    ("JPY", r"yên\b|yen\b"),
    ("CNY", r"nhân dân tệ\b|yuan\b"),
    ("KRW", r"won\b"),
    ("GBP", r"bảng anh\b|pounds?\b"),
]


def _alternatives(words) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


def _number_words(lang: str, scales: str) -> str:
    """Mẫu cho số viết bằng chữ, dạng ghép đứng trước: "hai mươi lăm", "mười một", "một tỷ", "twenty-five", "half a billion"."""
    if lang == "vi":
        # "mười năm" là mười năm trời, còn số 15 luôn viết "mười lăm".
        return (r"(?:hai|ba|bốn|năm|sáu|bảy|tám|chín)\s+mươi(?:\s+(?:mốt|hai|ba|bốn|tư|lăm|sáu|bảy|tám|chín))?"
                r"|mười(?:\s+(?:một|hai|ba|bốn|lăm|sáu|bảy|tám|chín))?"
                rf"|(?:một|năm|nửa)(?=\s+(?:{scales})\b)|hai|ba|bốn|sáu|bảy|tám|chín")
    tens = "|".join(w for w, v in WORDS["en"].items() if isinstance(v, int) and v >= 20)
    ones = "one|two|three|four|five|six|seven|eight|nine"
    plain = _alternatives(w for w in WORDS["en"] if w not in ("a", "an", "half"))
    return rf"(?:{tens})[\s-](?:{ones})|{plain}|half(?:\s+an?)?(?=[\s-]+(?:{scales})\b)|an?(?=\s+(?:{scales})\b)"


# "tăng 10 lần", "nhanh hơn khoảng 30 lần" là gấp mấy lần. "mô phỏng 861 lần", "10 lần thử" là đếm số lần.
MULTIPLIER_CUE = re.compile(r"\b(?:gấp|tăng|giảm|hơn|kém|lên|xuống|tới|đến|bằng|vượt)\s+(?:(?:khoảng|gần|hơn|tới|đến|ít nhất|tối đa)\s+)?$", re.IGNORECASE)
NOT_A_BILLION = r"(?!\s+(?:lệ|số|giá|trọng|suất|phú)\b)"  # "tỷ lệ", "tỷ số", "tỷ giá" không phải là một tỷ


def _build(lang: str) -> re.Pattern:
    scales = _alternatives(SCALES).replace("tỷ", "tỷ" + NOT_A_BILLION).replace("tỉ", "tỉ" + NOT_A_BILLION)
    units = "|".join(f"(?P<u{i}>{pattern})" for i, (_, pattern) in enumerate(UNITS)).replace(" ", r"\ ")  # VERBOSE bỏ dấu cách
    return re.compile(rf"""
        (?P<date>(?<![\d/.,])(?P<d1>\d{{1,2}})/(?P<d2>\d{{1,2}})(?:/(?P<year>\d{{4}}))?(?![\d/]))
      | (?P<vimonth>\btháng\s+(?P<vm>\d{{1,2}}(?![\d.,]*\d)|(?:{_alternatives(VI_MONTHS)})\b))
      | (?P<enmonth>\b(?-i:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|June?|July?|Aug(?:ust)?
            |Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|May(?=\s+\d)|(?<=\d\s)May)\b)
      | (?P<weekday>\bthứ\s+(?:hai|ba|tư|năm|sáu|bảy)\b)
      | (?P<multiple>\b(?:{_alternatives(MULTIPLES[lang])})\b(?!(?:\s+an?)?[\s-]+(?:{scales})\b))
      | (?P<number>
            (?P<times>\bgấp\s+)?
            (?:(?P<sign>(?<![A-Za-z])(?:US|NT|HK|[SACR])?\$|€|£|¥|₩|\bUSD\s?|\bEUR\s?)\s?)?
            (?:(?P<digits>\d+(?:[.,]\d+)*)|\b(?P<word>{_number_words(lang, scales)})\b)
            (?:(?P<short>(?-i:[MBKkmb]))\b(?!['’]|-\d))?
            (?P<scales>(?:[\s-]*(?:{scales})\b)*)
            (?:[\s-]*(?:{units}))?
        )
    """, re.IGNORECASE | re.VERBOSE)


PATTERNS = {lang: _build(lang) for lang in ("vi", "en")}
VIETNAMESE = re.compile(r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.IGNORECASE)
RANGE = re.compile(r"\s*(?:-|–|to|đến|tới)\s*", re.IGNORECASE)


def detect_lang(text: str) -> str:
    return "vi" if VIETNAMESE.search(unicodedata.normalize("NFC", text)) else "en"


def _decimals(digits: str, lang: str) -> list[Decimal]:
    """Đọc phần chữ số. Dạng lạ như phiên bản 5.1.2 được tách thành từng số."""
    group, point = (".", ",") if lang == "vi" else (",", ".")
    if re.fullmatch(rf"[1-9]\d{{0,2}}(?:\{group}\d{{3}})+(?:\{point}\d+)?", digits):
        return [Decimal(digits.replace(group, "").replace(point, "."))]
    if len(re.findall(r"[.,]", digits)) <= 1:
        return [Decimal(digits.replace(",", "."))]
    return [Decimal(part) for part in re.split(r"[.,]", digits)]


def _word_value(phrase: str, lang: str) -> Decimal:
    """Giá trị của số viết bằng chữ, gồm cả dạng ghép."""
    words = re.split(r"[\s-]+", phrase.lower())
    if "mươi" in words:
        return Decimal(WORDS[lang][words[0]] * 10 + (WORDS[lang][words[2]] if len(words) > 2 else 0))
    if words[0] == "half":
        return Decimal("0.5")
    return sum((Decimal(WORDS[lang][word]) for word in words), Decimal(0))


def _read_number(m: re.Match, lang: str) -> tuple[list[Decimal], int, str]:
    if m["digits"]:
        values = _decimals(m["digits"], lang)
    else:
        values = [_word_value(m["word"], lang)]
    sign = CURRENCY_SIGNS.get((m["sign"] or "").strip().lower(), "")
    scale = 1
    short = m["short"]
    if short and m["digits"]:
        # "70m" có thể là mét, "4K" là độ phân giải: chỉ tính khi có ký hiệu tiền, viết hoa M/B, hoặc từ 10K trở lên.
        if sign or short in "MB" or (short in "Kk" and values[0] >= 10):
            scale *= SHORT_SCALES[short.lower()]
    for word in re.findall(r"\w+", m["scales"] or ""):
        scale *= SCALES[word.lower()]
    unit = next((name for i, (name, _) in enumerate(UNITS) if m[f"u{i}"]), "")
    if unit == "x" and not m["times"] and m.group().lower().endswith("lần") and not MULTIPLIER_CUE.search(m.string[:m.start()]):
        unit = "lần"
    return values, scale, unit or sign or ("x" if m["times"] else "")


GENERATION = re.compile(r"\d[GD](?![A-Za-z0-9])")

# Tiếng Nhật, tiếng Trung viết số liền với chữ: "約6万件" là khoảng 60.000, "10月" là tháng 10, "1億2000万円".
CJK_TEXT = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
CJK_SCALES = {"百": 10**2, "千": 10**3, "万": 10**4, "萬": 10**4, "億": 10**8, "亿": 10**8, "兆": 10**12}
CJK_UNITS = [("month", "月"), ("%", "%|パーセント"), ("x", "倍"), ("JPY", "円|日元"), ("USD", "米ドル|ドル|美元"),
             ("CNY", "人民元|元"), ("EUR", "ユーロ|欧元"), ("KRW", "ウォン")]
CJK_SEGMENT = re.compile(rf"(\d+(?:[.,]\d+)*)([{''.join(CJK_SCALES)}]*)")
CJK_NUMBER = re.compile(rf"(?P<body>(?:{CJK_SEGMENT.pattern})+)(?:" + "|".join(f"(?P<c{i}>{p})" for i, (_, p) in enumerate(CJK_UNITS)) + ")?")


def _cjk_number(text: str, start: int) -> tuple[list[Num], int] | None:
    """Số có 万, 億 hoặc đơn vị kiểu Nhật, Trung bắt đầu tại `start`. Trả về None nếu chỉ là chữ số trơn."""
    m = CJK_NUMBER.match(text, start)
    segments = CJK_SEGMENT.findall(m["body"])
    unit = next((name for i, (name, _) in enumerate(CJK_UNITS) if m[f"c{i}"]), "")
    scaled = any(scale for _, scale in segments)
    if not scaled and not unit:
        return None
    if len(segments) == 1 and not scaled:
        values = _decimals(segments[0][0], "en")
    else:  # "1億2000万" là 100.000.000 + 20.000.000
        values = [sum((_decimals(digits, "en")[0] * math.prod(CJK_SCALES[ch] for ch in scale) for digits, scale in segments), Decimal(0))]
    if unit == "month" and (scaled or not 1 <= values[0] <= 12):
        unit = ""
    return [Num(value, unit, m.group()) for value in values], m.end()


def _inside_name(text: str, start: int, end: int) -> bool:
    """Chữ số dính liền sau chữ cái thuộc về một cái tên: "W3C", "IPv6", "GPT4". Riêng "Q3" là quý 3, "FY2027" là năm tài chính.

    "5G", "3D" cũng là tên của một thế hệ mạng, một kiểu hình, không phải số lượng.
    """
    if end - start == 1 and GENERATION.match(text, start):
        return True
    if start == 0 or not text[start - 1].isalpha() or CJK_TEXT.match(text[start - 1]):
        return False  # tiếng Nhật, tiếng Trung không có dấu cách: chữ đứng trước không làm con số thành tên
    return not re.search(r"\b(?:Q|FY|CY)$", text[:start], re.IGNORECASE)


DOTTED_DATE = re.compile(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?")


def _dotted_date(digits: str) -> list[Num]:
    """Một số báo tiếng Việt viết ngày bằng dấu chấm: "21.12", "2.12.2026"."""
    m = DOTTED_DATE.fullmatch(digits)
    if not m or not (1 <= int(m[1]) <= 31 and 1 <= int(m[2]) <= 12):
        return []
    return [Num(Decimal(m[1]), "", digits), Num(Decimal(m[2]), "month", digits)] + ([Num(Decimal(m[3]), "", digits)] if m[3] else [])


def parse_numbers(text: str, lang: str, quoted: bool = False) -> list[Num]:
    """Các con số trong `text`. `quoted` là khi đọc câu trích tiếng Việt: "21.12" được đọc thêm là ngày 21/12."""
    cjk = bool(CJK_TEXT.search(text))
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFKC" if cjk else "NFC", text))  # NFKC đổi "１０" thành "10", "％" thành "%"
    cjk_end = 0  # chỗ kết thúc của số kiểu Nhật, Trung vừa đọc
    found: list[Num] = []
    open_range: tuple[int, int] | None = None  # (vị trí trong found, chỗ kết thúc) của số chưa có đơn vị ngay trước
    for m in PATTERNS[lang].finditer(text):
        raw = m.group().strip()
        previous, open_range = open_range, None
        if m["date"]:
            first, second = int(m["d1"]), int(m["d2"])
            day, month = (first, second) if second <= 12 else (second, first)
            found.append(Num(Decimal(day), "", raw))
            found.append(Num(Decimal(month), "month" if month <= 12 else "", raw))
            if m["year"]:
                found.append(Num(Decimal(m["year"]), "", raw))
        elif m["vimonth"]:
            word = re.sub(r"\s+", " ", m["vm"].lower())
            found.append(Num(Decimal(VI_MONTHS.get(word) or int(word)), "month", raw))
        elif m["enmonth"]:
            found.append(Num(Decimal(EN_MONTHS.index(raw[:3].lower()) + 1), "month", raw))
        elif m["multiple"]:
            found.append(Num(Decimal(MULTIPLES[lang][re.sub(r"\s+", " ", raw.lower())]), "x", raw))
        elif m["number"]:
            if cjk and m["digits"]:
                if m.start("digits") < cjk_end:
                    continue  # phần sau của "1億2000万", đã tính
                read = _cjk_number(text, m.start("digits"))
                if read and not (len(m["digits"]) == 1 and GENERATION.match(text, m.start("digits"))):
                    found.extend(read[0])
                    cjk_end = read[1]
                    continue
            if m["digits"] and not m["sign"] and _inside_name(text, m.start("digits"), m.end("digits")):
                continue
            values, scale, unit = _read_number(m, lang)
            if previous and (scale != 1 or unit) and RANGE.fullmatch(text[previous[1]:m.start()]):
                # "10 đến 15%", "5-10 tỷ": số đầu dùng chung đơn vị với số sau.
                head = found[previous[0]]
                found[previous[0]] = Num(head.value * scale, unit, head.raw)
            found.extend(Num(value * scale, unit, raw) for value in values)
            if quoted and lang == "vi" and m["digits"] and scale == 1 and not unit:
                found.extend(_dotted_date(m["digits"]))
            if scale == 1 and not unit and len(values) == 1:
                open_range = (len(found) - 1, m.end())
    return found


def _supports(quoted: Num, written: Num) -> bool:
    if quoted.value != written.value:
        return False
    if written.unit == "lần":  # đếm số lần: "861 attempts", "3 times", "3 lần"
        return quoted.unit in ("", "x", "lần")
    if quoted.unit == "lần":
        return written.unit in ("", "x")
    return quoted.unit == written.unit or (written.unit == "" and quoted.unit in CURRENCIES)


def missing_numbers(text: str, quotes: list[tuple[str, str]]) -> list[str]:
    """Các số trong `text` (tiếng Việt) không có trong câu trích nào. `quotes` là (câu trích, ngôn ngữ)."""
    quoted = [n for quote, lang in quotes for n in parse_numbers(quote, lang, quoted=True)]
    return [n.raw for n in parse_numbers(text, "vi") if not any(_supports(q, n) for q in quoted)]
