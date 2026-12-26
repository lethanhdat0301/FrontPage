"""Chia nội dung thành các phần đủ ngắn để tạo giọng đọc, giữ nguyên từng chữ."""
import re
import textwrap

MAX_CHARS = 1800   # ElevenLabs khuyên không quá 2000 ký tự mỗi lần gọi; VieNeu không giới hạn
TEST_CHARS = 120   # khoảng 8 giây

ABBREVIATIONS = {"tp", "ts", "ths", "gs", "pgs", "bs", "ks", "tx", "tt",
                 "mr", "mrs", "ms", "dr", "st", "vs", "no"}


def _paragraphs(text):
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.replace("\ufeff", "").splitlines())
    return [line for line in lines if re.search(r"\w", line)]


def _sentences(paragraph):
    """Ngắt sau . ! ? … khi phần tiếp theo mở đầu bằng chữ hoa hoặc số."""
    parts, start = [], 0
    for m in re.finditer(r"[.!?…]+[\"”’)]*\s+", paragraph):
        following = paragraph[m.end():].lstrip("\"“‘([")
        word = re.search(r"(\w*)$", paragraph[start:m.start()]).group(1).lower()
        if not following or not (following[0].isupper() or following[0].isdigit()):
            continue
        if word in ABBREVIATIONS and m.group().startswith("."):
            continue
        parts.append(paragraph[start:m.end()].strip())
        start = m.end()
    return parts + [paragraph[start:].strip()]


def split(text, limit=MAX_CHARS):
    """Ngắt giữa hai đoạn văn; chỉ ngắt giữa hai câu khi một đoạn văn dài hơn giới hạn."""
    parts = []
    for paragraph in _paragraphs(text):
        pieces = [paragraph]
        if len(paragraph) > limit:
            pieces = [p for s in _sentences(paragraph) for p in textwrap.wrap(
                s, limit, break_on_hyphens=False)]
        for i, piece in enumerate(pieces):
            joint = "\n\n" if i == 0 else " "
            if parts and len(parts[-1]) + len(joint) + len(piece) <= limit:
                parts[-1] += joint + piece
            else:
                parts.append(piece)
    return parts


def opening(text):
    """Vài câu đầu, để làm video thử."""
    result = ""
    for sentence in (s for p in _paragraphs(text) for s in _sentences(p)):
        result = f"{result} {sentence}".strip()
        if len(result) >= TEST_CHARS:
            break
    return [result[:MAX_CHARS]] if result else []
