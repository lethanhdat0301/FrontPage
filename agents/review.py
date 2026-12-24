"""Báo cáo duyệt: đặt từng câu của bản nháp cạnh câu trích gốc để người biên tập soát nhanh."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize  # noqa: E402

LABELS = {"xac_minh": "Đã xác minh", "mot_nguon": "Một nguồn", "theo_cong_bo": "Theo công bố",
          "mau_thuan": "Mâu thuẫn", "khong_co_nguon": "Không có nguồn"}
CONFIDENCE = {"cao": "Cao", "trung_binh": "Trung bình", "thap": "Thấp"}
SECTION_NAMES = {"headline": "Tiêu đề lớn", "summary": "Tóm tắt", "what": "Chuyện gì"}


def _plain(text: str) -> str:
    """Chữ lấy từ ngoài vào không được tạo link, thẻ HTML hay dòng mới trong báo cáo."""
    return re.sub(r"([\\`\[\]<>])", r"\\\1", re.sub(r"\s+", " ", text or "").strip())


def _link(name: str, url: str) -> str:
    return f"[{_plain(name)}](<{re.sub(r'[<>\s]', '', url)}>)"


def _evidence(ids: list[str], claims: dict[str, dict], docs: dict[str, dict]) -> list[str]:
    lines = []
    for claim in (claims[i] for i in ids if i in claims):
        lines.append(f"  - **{LABELS[claim['label']]}**: {_plain(claim['text'])}")
        for entry, (quote, doc) in zip(claim["evidence"], summarize.quoted_docs(claim, docs)):
            who = f", thuật lại lời {_plain(entry['stated_by'])}" if entry.get("stated_by") else ""
            # Bảng nguồn của QACI coi hạng E là nơi phát hiện tin, nên người duyệt cần thấy câu nào dựa vào đó.
            weak = ", nguồn hạng E, chỉ nên dùng để phát hiện tin" if doc["rank"] == "E" else ""
            lines.append(f"    - \"{_plain(quote)}\" ({_link(doc['source'], doc['url'])}{who}{weak})")
    return lines


def _story(story: dict, claims: dict[str, dict], docs: dict[str, dict]) -> list[str]:
    lines = []
    for name, label in SECTION_NAMES.items():
        for sentence in summarize.sentences(story, name):
            lines += [f"- {label}: {_plain(sentence['text'])}", *_evidence(sentence["claims"], claims, docs)]
    number = story["number"]
    if number:
        lines += [f"- Con số: {_plain(number['value'])}, {_plain(number['meaning'])}", *_evidence(number["claims"], claims, docs)]
    return [*lines, "", "*Nhận định của máy, không có trích dẫn:*", "",
            f"- Vì sao quan trọng: {_plain(story['why'])}", f"- FPT nên làm gì: {_plain(story['todo'])}", ""]


def _why_dropped(candidate: dict) -> str:
    if candidate["error"]:
        return candidate["error"]
    if candidate["sponsored"]:
        return "bài quảng cáo hoặc được tài trợ"
    if not candidate["claims"]:
        return "không rút được khẳng định nào"
    main = candidate["claims"][0]
    if main["label"] == "mau_thuan":
        return "các nguồn nói trái nhau: " + "; ".join(c["note"] for c in main["conflicts"])
    if not main["evidence"]:
        return "sự kiện chính không có câu trích nào khớp với bài gốc"
    if not main["missing_numbers"]:
        return "sự kiện chính chỉ có trên trang ngoài danh sách tin cậy"
    return f"sự kiện chính có số không nằm trong câu trích: {', '.join(main['missing_numbers'])}"


def render(week: str, result: dict, verification: dict, evidence: dict, llm) -> str:
    docs = {f"{c['id']}:{d['doc_id']}": d for c in evidence["candidates"] for d in c["docs"]}
    claims = {claim["id"]: claim for c in verification["candidates"] for claim in c["claims"]}
    drafted = (result["draft"] or {}).get("stories", [])
    lines = [f"# Báo cáo duyệt bản nháp tuần {week}", "",
             "Máy đã dò từng câu trích và từng con số trong bài gốc. Việc của người duyệt là xem câu tiếng Việt có nói đúng ý câu trích không, "
             "và quyết định phần nhận định.", ""]

    warnings = [*result["warnings"], *evidence["warnings"]]
    if warnings:
        lines += ["## Cảnh báo", "", *(f"- {_plain(w)}" for w in warnings), ""]

    if result["stories"]:
        lines += ["## Các tin trong bản nháp" if drafted else "## Các tin đã đạt kiểm tra (chưa thành bản nháp)", ""]
    for number, story in enumerate(result["stories"], 1):
        lines += [f"### {number}. {_plain(story['title'])}", ""]
        if drafted:
            entry = drafted[number - 1]
            lines += [f"Độ tin cậy: **{CONFIDENCE[entry['verification']['confidence']]}**" + (". Tin chính." if entry.get("lead") else ""), ""]
        lines += _story(story, claims, docs)

    if result["rejected"]:
        lines += ["## Cần người sửa", "", "Các tin này không vào bản nháp vì còn lỗi sau một lần sửa.", ""]
        for entry in result["rejected"]:
            lines += [f"### {_plain(entry['story']['title'])}", "", *(f"- Lỗi: {_plain(p)}" for p in entry["problems"]), "",
                      *_story(entry["story"], claims, docs)]

    dropped = [c for c in verification["candidates"] if c["confidence"] == "thap"]
    lines += ["## Ứng viên bị loại", ""]
    lines += [f"- {_plain(c['event'])}: {_plain(_why_dropped(c))}" for c in dropped] or ["Không có."]
    failed = {d["url"]: d for d in docs.values() if d["fulltext_status"] == "failed"}
    if failed:
        lines += ["", "## Bài không lấy được toàn văn", "", "Bài đã thu thập thì được kiểm bằng tiêu đề và tóm tắt trong feed. Bài tìm thêm thì bị bỏ qua.", "",
                  *(f"- {_link(d['source'], d['url'])}: {_plain(d['error'])}" for d in failed.values())]
    lines += ["", "## Lần chạy này", "",
              f"{llm.calls} lời gọi Claude, dùng lại {llm.cached_calls} câu trả lời đã lưu, chi phí ước tính {llm.spent:.2f} USD."]
    return "\n".join(lines) + "\n"
