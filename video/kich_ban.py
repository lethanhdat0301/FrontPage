"""Đổi các tin đã chọn trong web/issue-tuan.js, web/issue.js (bản tin tuần) hoặc web/issue-ngay.js (bản tin ngày) thành kịch bản video.

Chỉ dùng chữ và số có sẵn trong bản tin, cộng lời đọc người dùng đã sửa trên trang; không viết thêm nhận định.
"""
import datetime
import json
import re
import unicodedata

MARK = re.compile(r"window\.(?:FRONT|WEEKLY|DAILY)_PAGE = ")
BRACE = re.compile(r"\{([^|{}]+)\|([^|{}]+)\}")
DIGITS = "không một hai ba bốn năm sáu bảy tám chín".split()
SOURCES = re.compile(r"\b(\d+) nguồn\b")


class ScriptError(ValueError):
    pass


def load_issue(path):
    text = path.read_text("utf-8")
    page, _ = json.JSONDecoder().raw_decode(text, MARK.search(text).end())
    return page


# --- Cách đọc -----------------------------------------------------------------
def check_braces(line):
    if re.search(r"[{}|]", BRACE.sub("", line)):
        raise ScriptError(f"Cách đọc phải viết dạng {{chữ hiện|cách đọc}}. Xem lại câu: {line}")


def pronounce(line, words):
    """Gắn cách đọc cho các tên có trong bảng `words`. Chỗ người dùng tự ghi {hiện|đọc} được giữ nguyên.

    Dấu đứng ngay trước ngoặc nhọn được đưa vào phần chữ hiện, vì bộ dựng chỉ nhận ngoặc ở đầu một từ.
    """
    line = " ".join(line.split())
    check_braces(line)
    if words:
        names = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        name = re.compile(rf"(?<!\S)([^\s\w{{]*)({names})(?:-(\d+(?:\.\d+)*))?(?=[^\s\w{{|]*(?:\s|$))")   # kèm số phiên bản: GPT-6.2
        parts, last = [], 0
        for kept in [*BRACE.finditer(line), None]:
            piece = line[last:kept.start()] if kept else line[last:]
            parts.append(name.sub(lambda m: f"{{{m[1]}{m[2]}{'-' + m[3] if m[3] else ''}|{words[m[2]]}{' ' + m[3] if m[3] else ''}}}", piece))
            if kept:
                parts.append(kept[0])
                last = kept.end()
        line = "".join(parts)
    return re.sub(r"(?<!\S)([^\s\w{|}]+)\{([^|{}]+)\|", r"{\1\2|", line)


def shown(line):
    return BRACE.sub(r"\1", line)


def _words(text):
    words = (re.sub(r"[^\w]", "", unicodedata.normalize("NFC", w).lower()) for w in text.split())
    return [w for w in words if w]


def _find(line, value):
    """Cách con số `value` được viết trong câu: "6 tháng" có thể là "sáu tháng". Không có thì trả về None."""
    first, _, rest = value.partition(" ")
    forms = [value] + ([f"{DIGITS[int(first)]} {rest}"] if rest and re.fullmatch("[1-9]", first) else [])
    return next((form for form in forms if _contains(line, form)), None)


def _contains(line, phrase):
    words, want = _words(shown(line)), _words(phrase)
    return bool(want) and any(words[i:i + len(want)] == want for i in range(len(words) - len(want) + 1))


# --- Bảng ---------------------------------------------------------------------
# Bảng chữ: MC chỉ vào dòng cuối ("chi"), vì chỉ vào dòng trên thì cánh tay che dòng dưới.
def _story_scenes(story, field, lines, image):
    """Tối đa ba cảnh cho một tin: ảnh (hoặc tên tin), con số, số nguồn đưa tin."""
    last = SOURCES.search(shown(lines[-1]))
    tail = lines[-1:] if len(lines) > 1 and last and int(last[1]) == story.get("sources") else []
    body = lines[:-1] if tail else lines

    number, split = story.get("number"), len(body)
    if number:
        split = next((i for i, line in enumerate(body) if i and _find(line, number["value"])), 1)
    first, second = body[:split], body[split:]

    if image:
        board = {"loai": "anh", "muc": [{"tep": image, "chu": f"Ảnh: {story['image']['source']}"}]}
    else:
        board = {"loai": "chu", "muc": [{"chu": story["short"], "co": "vua"},
                                        {"chu": field, "co": "nho", "mau": "xanh", "chi": True}]}
    scenes = [{"loi": first, "bang": board}]
    if second:
        value = {"chu": number["value"], "co": "lon", "mau": "cam"}
        meaning = {"chu": number["meaning"], "co": "nho", "chi": True}
        found = _find(second[0], number["value"])
        if found:
            value["khi"] = meaning["khi"] = found
        scenes.append({"loi": second, "bang": {"loai": "chu", "muc": [
            value, meaning]}})
    if tail:
        scenes.append({"loi": tail, "bang": {"loai": "so", "muc": [
            {"so": story["sources"], "chu": "nguồn cùng đưa tin", "chi": True}]}})
    return scenes


def week_number(issue):
    found = re.search(r"W(\d+)", issue["week"])
    return int(found[1]) if found else issue["week"]


def day_of(issue):
    """Ngày của bản tin ngày; bản tin tuần thì trả về None."""
    return datetime.date.fromisoformat(issue["day"]) if issue.get("day") else None


def slug(issue):
    """Phần đầu tên thư mục video: "tuan-52" hoặc "ngay-2026-12-27"."""
    return f"ngay-{issue['day']}" if issue.get("day") else f"tuan-{week_number(issue)}"


def label(issue):
    day = day_of(issue)
    return f"Ngày {day.day}/{day.month}" if day else f"Tuần {week_number(issue)}"


def week_days(issue):
    """"2026-W52" -> "Từ ngày 21 đến ngày 27 tháng 12"."""
    year, week = map(int, re.fullmatch(r"(\d+)-W(\d+)", issue["week"]).groups())
    first, last = (datetime.date.fromisocalendar(year, week, day) for day in (1, 7))
    month = "" if first.month == last.month else f" tháng {first.month}"
    return f"Từ ngày {first.day}{month} đến ngày {last.day} tháng {last.month}"


def build_news(page, parts, settings, images):
    """Kiểu thời sự: đọc đủ lời của từng tin, trên hình chỉ có tiêu đề, ảnh bài báo và chữ chạy.

    Câu đầu của mỗi tin là tiêu đề: lúc đọc câu này ảnh phủ kín màn hình (dung.py, thoi-su.js).
    """
    stories = {s["id"]: s for s in page["stories"]}
    total, scenes = sum(p["id"] in stories for p in parts), []
    week, day = label(page["issue"]), day_of(page["issue"])
    if day:
        weekday = "Chủ nhật" if day.isoweekday() == 7 else f"Thứ {DIGITS[day.isoweekday() + 1].replace('bốn', 'tư')}"
        under, days = f"{weekday}, {day:%d/%m/%Y}", f"{weekday}, {total} tin trong ngày"
    else:
        under = days = week_days(page["issue"])
    for part in parts:
        story = stories.get(part["id"])
        board = {"loai": "tin", "nhan": page["issue"].get("name", "FPT Tech Pulse"), "phu": under, "tieu_de": settings["title"]}
        if story:
            board = {"loai": "tin", "nhan": page["fields"][story["field"]], "phu": f"Nguồn: {story['source']}" if day else f"{story['sources']} nguồn đưa tin", "tieu_de": story["title"],
                     "dem": f"Tin {sum(s['bang'].get('dem') is not None for s in scenes) + 1}/{total}"}
            if part["id"] in images:
                board |= {"tep": images[part["id"]], "nguon_anh": f"Ảnh: {story['image']['source']}"}
        board["muc"] = [{}]
        scenes.append({"loi": [pronounce(line, settings["words"]) for line in part["lines"]], "nghi": 1.1, "bang": board})
    name = re.sub(rf"[\s,]*{week}$", "", settings["title"], flags=re.I) or settings["title"]
    return {"kieu": "thoi_su", "that": {"anh": settings["photo_file"], "che_do": settings["mode"], "truong_quay": settings["studio"]},
            "ten": name, "tuan": week, "ngay": days, "chay": [s.get("headline", s["title"]) for s in page["stories"]],
            "nhan_chay": "Tin trong ngày" if day else "Tin trong tuần",
            "giong": settings["voice"], "cao_do": settings["pitch"], "nhac": settings["music"], "nghe_lai": settings["listen"], "ket": 2.2, "canh": scenes}


def build(page, parts, settings, images):
    """parts: [{"id": id tin hoặc None, "lines": [...]}]. images: {id tin: tên file ảnh trong thư mục video}."""
    if settings["presenter"] == "that":
        return build_news(page, parts, settings, images)
    stories = {s["id"]: s for s in page["stories"]}
    scenes = []
    for index, part in enumerate(parts):
        lines = [pronounce(line, settings["words"]) for line in part["lines"]]
        story = stories.get(part["id"])
        if story:
            scenes += _story_scenes(story, page["fields"][story["field"]], lines, images.get(part["id"]))
        else:
            big = "Cảm ơn quý vị" if index else "Điểm tin công nghệ"
            scenes.append({"loi": lines, "bang": {"loai": "chu", "muc": [
                {"chu": big, "co": "vua"},
                {"chu": label(page["issue"]), "co": "vua", "mau": "cam"},
                {"chu": page["issue"]["meeting"], "co": "nho", "mau": "xam", "chi": not index}]}})
    return {"tieu_de": settings["title"], "phu_de": "", "giong": settings["voice"], "cao_do": settings["pitch"],
            "nguoi": {"ao": settings["shirt"], "toc": settings["hair"]}, "hien_phu_de": settings["captions"],
            "nhac": settings["music"], "nghe_lai": settings["listen"], "ket": 1.8, "canh": scenes}
