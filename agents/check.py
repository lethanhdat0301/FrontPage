"""Kiểm chứng bằng code: câu trích có thật không, có mấy nguồn độc lập, khẳng định mang nhãn gì.

Model chỉ đề xuất khẳng định và câu trích. Mọi quyết định "đã xác minh" nằm ở đây.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

import numcheck

QUOTE_MIN_CHARS = 20
QUOTE_MIN_WORDS = 4
NOT_INDEPENDENT = ("D", "E")  # hạng nguồn không bao giờ được đếm là nguồn độc lập
QUOTE_MIN_CJK = 10  # tiếng Nhật, Trung, Hàn không có dấu cách giữa các từ, nên đếm chữ thay cho đếm từ
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
LEVEL = {"xac_minh": "cao", "mot_nguon": "trung_binh", "theo_cong_bo": "trung_binh",
         "mau_thuan": "thap", "khong_co_nguon": "thap"}
CONFIDENCE_ORDER = ("thap", "trung_binh", "cao")
_TYPOGRAPHY = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2032": "'", "\u2033": '"',
                             "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-"})


# ---------- Trích dẫn ----------

def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").translate(_TYPOGRAPHY).casefold()
    return re.sub(r"\s+", " ", text).strip()


_SCALE_NEXT = re.compile(rf"\w|[.,]\d|\s*%|[\s-]*(?:percent|per cent|phần trăm|{'|'.join(numcheck.SCALES)})\b")


def _wordy(ch: str) -> bool:
    """Chữ cái hoặc chữ số của một từ viết liền. Chữ Nhật, Trung, Hàn đứng sát nhau mà vẫn là các từ riêng."""
    return bool(ch) and (ch.isalnum() or ch == "_") and not CJK.match(ch)


def _whole(text: str, start: int, end: int) -> bool:
    """Đoạn khớp không được cắt ngang một từ hay con số: "3,000%" không phải là "13,000%", "$2" không phải "$2 billion"."""
    before, after = text[:start][-4:], text[end:end + 20]
    if _wordy(text[start]) and (_wordy(before[-1:]) or (text[start].isdigit() and re.search(r"\d[.,]$", before))):
        return False
    if text[start] == "$" and re.search(r"[a-z]$", before) and not re.search(r"\bus$", before):  # NT$, HK$
        return False
    if text[end - 1].isdigit():
        return not _SCALE_NEXT.match(after)
    return not (_wordy(text[end - 1]) and _wordy(after[:1]))


def quote_ok(quote: str, doc: dict) -> bool:
    """Câu trích phải nằm nguyên văn trong một phần của bài, và đủ dài để không khớp bừa.

    Bài tìm thêm chỉ được trích phần chữ do code tải về, vì tiêu đề của nó là do model viết ra.
    """
    needle = _normalize(quote).strip(" .,;:!?\"'…-")
    if CJK.search(needle):
        if len(CJK.findall(needle)) < QUOTE_MIN_CJK:
            return False
    elif len(needle) < QUOTE_MIN_CHARS or len(needle.split()) < QUOTE_MIN_WORDS:
        return False
    for part in ("fulltext",) if doc["found_by"] == "search" else ("title", "summary", "fulltext"):
        text = _normalize(doc.get(part) or "")
        start = text.find(needle)
        while start >= 0:
            if _whole(text, start, start + len(needle)):
                return True
            start = text.find(needle, start + 1)
    return False


def doc_lang(doc: dict) -> str:
    return numcheck.detect_lang(f"{doc.get('title') or ''} {doc.get('summary') or ''}")


# ---------- Nguồn độc lập ----------

def _load_sites(name: str) -> set[str]:
    return set(json.loads((Path(__file__).resolve().parent / name).read_text(encoding="utf-8")))


def load_trusted() -> set[str]:
    """Báo, cơ quan và tạp chí (hạng A, B, C): bài ở đây được tính là một nguồn độc lập."""
    return _load_sites("trusted_publishers.json")


def load_unreadable() -> set[str]:
    """Trang tin cậy nhưng chặn chương trình tải bài: bước tìm nguồn không lấy bài ở đây vì không trích được câu nào."""
    return _load_sites("unreadable_sites.json")


def load_community() -> set[str]:
    """Bản tin, blog cá nhân, cộng đồng, bảng xếp hạng (hạng E): chủ yếu để phát hiện tin, không tính là nguồn độc lập."""
    return _load_sites("community_sources.json")


def load_official() -> set[str]:
    """Trang của hãng, hiệp hội, quỹ, công ty tư vấn và kho paper (hạng D): lấy công bố gốc ở đây, không tính là nguồn độc lập."""
    return _load_sites("official_sources.json")


def is_trusted(url: str, trusted: set[str]) -> bool:
    """Trang của `url` có trong danh sách không. Mục có đường dẫn ("github.com/trending") chỉ khớp phần đó của trang."""
    try:
        parts = urlsplit(url)
        host, path = (parts.hostname or "").lower(), parts.path.lower().rstrip("/") + "/"
    except ValueError:  # link hỏng, thường do model chép sai
        return False
    for entry in trusted:
        domain, _, under = entry.lower().partition("/")
        if (host == domain or host.endswith("." + domain)) and path.startswith(f"/{under}/" if under else "/"):
            return True
    return False


# Chữ hay đi kèm tên báo mà không phân biệt báo này với báo khác. Viết không dấu.
_NAME_FILLERS = {"the", "hang", "tin", "bao", "to", "trang", "kenh", "dai", "theo", "technology", "tech", "news", "online"}
_NAME_ALIASES = {"nyt": "new york times", "wsj": "wall street journal", "ft": "financial times", "ap": "associated press",
                 "ttxvn": "thong tan xa viet nam", "vna": "thong tan xa viet nam"}


def _name_words(name: str) -> frozenset[str]:
    """Các chữ đặc trưng của tên báo: "hãng tin Reuters" và "Reuters" cho cùng kết quả."""
    text = unicodedata.normalize("NFD", _normalize(name)).replace("đ", "d")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\.(?:com|net|org|vn|co\.uk)\b", "", text)
    text = _NAME_ALIASES.get(text, text)
    words = frozenset(re.findall(r"\w+", text))
    return words - _NAME_FILLERS or words


def _counts(doc: dict, trusted: set[str]) -> bool:
    """Bài tìm thêm chỉ được dùng khi ở trang tin cậy, trang chính thức (hạng D) hoặc trang bản tin, cộng đồng (hạng E)."""
    return doc["found_by"] != "search" or doc["rank"] in NOT_INDEPENDENT or is_trusted(doc["url"], trusted)


def own_word(entry: dict, doc: dict) -> bool:
    """Câu trích là lời của chính bên được nói tới: bài do họ đăng, hoặc bài báo chỉ thuật lại lời họ.

    Nguồn hạng D và E luôn là lời của bên đăng, dù model có đánh dấu hay không.
    """
    return bool(entry.get("self_reported") or entry.get("stated_by") or doc["rank"] in NOT_INDEPENDENT)


def count_independent(evidence: list[dict], docs: dict[str, dict], trusted: set[str]) -> int:
    """Đếm số nguồn độc lập. Bài cùng tổ chức, cùng paper hoặc dẫn lại nhau được gom làm một.

    Bài chỉ thuật lại lời của bên được nói tới không phải là nguồn độc lập, dù có mấy báo cùng thuật lại.

    Hai tên báo được coi là một khi chữ của tên này nằm trọn trong tên kia. Gom nhầm chỉ làm nhãn thấp đi.
    """
    parent: dict[tuple, tuple] = {}

    def find(node: tuple) -> tuple:
        parent.setdefault(node, node)
        while parent[node] != node:
            node = parent[node]
        return node

    def join(a: tuple, b: tuple) -> None:
        parent[find(b)] = find(a)

    counted = []
    for entry in evidence:
        doc = docs[entry["doc_id"]]
        if not _counts(doc, trusted):
            continue
        counted.append(entry)
        node = ("doc", doc["doc_id"])
        for name in (doc["org"], doc["source"]):
            if name:
                join(("name", _name_words(name)), node)
        if doc.get("arxiv_id"):
            join(("paper", doc["arxiv_id"]), node)
        citing = entry.get("citing")
        if citing:
            join(("doc", citing) if citing in docs else ("name", _name_words(citing)), node)
    names = [node for node in parent if node[0] == "name" and node[1]]
    for a in names:
        for b in names:
            if a[1] < b[1]:
                join(a, b)
    own_words = {find(("doc", e["doc_id"])) for e in counted if own_word(e, docs[e["doc_id"]])}
    return len({find(("doc", e["doc_id"])) for e in counted} - own_words)


# ---------- Nhãn ----------

def label_claim(claim: dict, docs: dict[str, dict], trusted: set[str]) -> dict:
    """Trả về khẳng định chỉ còn trích dẫn có thật, kèm nhãn."""
    def valid(entry: dict) -> bool:
        doc = docs.get(entry["doc_id"])
        return doc is not None and quote_ok(entry["quote"], doc)

    evidence = [e for e in claim["evidence"] if valid(e)]
    conflicts = [c for c in claim["conflicts"] if valid(c)]
    rejected = [e for e in [*claim["evidence"], *claim["conflicts"]] if not valid(e)]
    missing = numcheck.missing_numbers(claim["text"], [(e["quote"], doc_lang(docs[e["doc_id"]])) for e in evidence])

    if not evidence or missing:
        label = "khong_co_nguon"
    elif conflicts:
        label = "mau_thuan"
    else:
        independent = count_independent(evidence, docs, trusted)
        # Nguồn hạng A tự đưa tin thì đủ. Nguồn hạng A thuật lại lời một hãng thì vẫn là lời của hãng.
        if independent >= 2 or any(docs[e["doc_id"]]["rank"] == "A" and not e.get("stated_by") for e in evidence):
            label = "xac_minh"
        elif independent == 1:
            label = "mot_nguon"
        elif any(own_word(e, docs[e["doc_id"]]) and _counts(docs[e["doc_id"]], trusted) for e in evidence):
            label = "theo_cong_bo"
        else:
            label = "khong_co_nguon"  # chỉ có trên trang ngoài cả hai danh sách
    return {**claim, "evidence": evidence, "conflicts": conflicts, "label": label,
            "rejected_quotes": rejected, "missing_numbers": missing}


def lowest(levels) -> str:
    return min(levels, key=CONFIDENCE_ORDER.index, default="thap")


def candidate_confidence(claims: list[dict], sponsored: bool) -> str:
    """Độ tin cậy theo sự kiện chính, tức khẳng định đầu tiên."""
    if not claims or sponsored:
        return "thap"
    return LEVEL[claims[0]["label"]]
