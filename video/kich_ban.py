"""Đổi các tin đã chọn trong web/issue.js thành kịch bản video.

Chỉ dùng chữ và số có sẵn trong bản tin, cộng lời đọc người dùng đã sửa trên trang; không viết thêm nhận định.
"""
import json
import re
import unicodedata

MARK = "window.FRONT_PAGE = "
BRACE = re.compile(r"\{([^|{}]+)\|([^|{}]+)\}")
DIGITS = "không một hai ba bốn năm sáu bảy tám chín".split()
SOURCES = re.compile(r"\b(\d+) nguồn\b")


class ScriptError(ValueError):
    pass


def load_issue(path):
    text = path.read_text("utf-8")
    page, _ = json.JSONDecoder().raw_decode(text, text.index(MARK) + len(MARK))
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
        name = re.compile(rf"(?<!\S)([^\s\w{{]*)({names})(?=[^\s\w{{|]*(?:\s|$))")
        parts, last = [], 0
        for kept in [*BRACE.finditer(line), None]:
            piece = line[last:kept.start()] if kept else line[last:]
            parts.append(name.sub(lambda m: f"{{{m[1]}{m[2]}|{words[m[2]]}}}", piece))
            if kept:
                parts.append(kept[0])
                last = kept.end()
        line = "".join(parts)
    return re.sub(r"(?<!\S)([^\s\w{|}]+)\{([^|{}]+)\|", r"{\1\2|", line)


def shown(line):
    return BRACE.sub(r"\1", line)


def spoken(line):
    return BRACE.sub(r"\2", line)


def _words(text):
    words = (re.sub(r"[^\w]", "", unicodedata.normalize("NFC", w).lower()) for w in text.split())
    return [w for w in words if w]


def _find(line, value):
    """Cách con số `value` được viết trong câu: "6 tháng" có thể là "sáu tháng". Không có thì trả về None."""
    first, _, rest = value.partition(" ")
    forms = [value] + ([f"{DIGITS[int(first)]} {rest}"] if rest and first in "123456789" else [])
    return next((form for form in forms if _contains(line, form)), None)


def _contains(line, phrase):
    words, want = _words(shown(line)), _words(phrase)
    return bool(want) and any(words[i:i + len(want)] == want for i in range(len(words) - len(want) + 1))


# --- Bảng ---------------------------------------------------------------------
# Bảng chữ: MC chỉ vào dòng cuối ("chi"), vì chỉ vào dòng trên thì cánh tay che dòng dưới.
def _story_scenes(story, field, lines, image):
    """Tối đa ba cảnh cho một tin: ảnh (hoặc tên tin), con số, số nguồn đưa tin."""
    last = SOURCES.search(shown(lines[-1]))
    tail = lines[-1:] if len(lines) > 1 and last and int(last[1]) == story["sources"] else []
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
        found = _find(second[0], number["value"])
        if found:
            value["khi"] = found
        scenes.append({"loi": second, "bang": {"loai": "chu", "muc": [
            value, {"chu": number["meaning"], "co": "nho", "chi": True}]}})
    if tail:
        scenes.append({"loi": tail, "bang": {"loai": "so", "muc": [
            {"so": story["sources"], "chu": "nguồn cùng đưa tin", "chi": True}]}})
    return scenes


def week_number(issue):
    found = re.search(r"W(\d+)", issue["week"])
    return int(found[1]) if found else issue["week"]


def build(page, parts, settings, images):
    """parts: [{"id": id tin hoặc None, "lines": [...]}]. images: {id tin: tên file ảnh trong thư mục video}."""
    stories = {s["id"]: s for s in page["stories"]}
    week, scenes = week_number(page["issue"]), []
    for index, part in enumerate(parts):
        lines = [pronounce(line, settings["words"]) for line in part["lines"]]
        story = stories.get(part["id"])
        if story:
            scenes += _story_scenes(story, page["fields"][story["field"]], lines, images.get(part["id"]))
        else:
            big = "Cảm ơn quý vị" if index else "Điểm tin công nghệ"
            scenes.append({"loi": lines, "bang": {"loai": "chu", "muc": [
                {"chu": big, "co": "vua"},
                {"chu": f"Tuần {week}", "co": "vua", "mau": "cam"},
                {"chu": page["issue"]["meeting"], "co": "nho", "mau": "xam", "chi": not index}]}})
    return {"tieu_de": settings["title"], "phu_de": "", "giong": settings["voice"], "cao_do": settings["pitch"],
            "nguoi": {"ao": settings["shirt"], "toc": settings["hair"]}, "hien_phu_de": settings["captions"],
            "nhac": settings["music"], "nghe_lai": settings["listen"], "ket": 1.8, "canh": scenes}


def plain_text(parts, words):
    """Lời đọc cho video HeyGen: chữ thường, mỗi phần một đoạn, tên riêng thay bằng cách đọc."""
    return "\n\n".join(" ".join(spoken(pronounce(line, words)) for line in part["lines"]) for part in parts)
