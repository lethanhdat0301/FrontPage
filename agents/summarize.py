"""Agent Tổng hợp: viết bản nháp bản tin từ các khẳng định đã kiểm chứng, rồi kiểm lại từng câu bằng code."""
from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
import build_issue  # noqa: E402
import check  # noqa: E402
import numcheck  # noqa: E402
import store  # noqa: E402
from llm import BudgetExceeded, LLMError, NoCredentials, Refused, ReplayMissing, as_data, load_prompt  # noqa: E402

LOG = logging.getLogger("tech_pulse")
STOP_THE_RUN = (BudgetExceeded, NoCredentials, ReplayMissing)
USABLE_LABELS = ("xac_minh", "mot_nguon", "theo_cong_bo")
MIN_STORIES = 10
SECURITY_FIELD = "An ninh mạng"
SENTENCE_FIELDS = ("headline", "summary", "what")
PLAIN_FIELDS = ("short", "title")
# Số ký tự tối đa của từng trường. prompts/summarize.md ghi đúng các số này, có test giữ cho hai bên khớp nhau.
# Mức của summary và what lấy theo bản tin QACI viết tay tuần 2026-W52, cộng thêm một ít.
LIMITS = {"short": 25, "title": 70, "headline": 60, "summary": 250, "what": 400}
# "theo dõi", "tiếp theo" không phải là dẫn lời ai.
ATTRIBUTION = re.compile(r"(?<!tiếp )(?<!kéo )\btheo\b(?! (?:dõi|đuổi|đó|hướng))|công bố|cho biết|tuyên bố", re.IGNORECASE)


def _object(**properties) -> dict:
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


TEXT = {"type": "string"}
IDS = {"type": "array", "items": TEXT}
SENTENCE = _object(text=TEXT, claims=IDS)
SENTENCES = {"type": "array", "items": SENTENCE}
SCHEMA = _object(stories={"type": "array", "items": _object(
    field={"type": "integer"}, short=TEXT, title=TEXT,
    headline=SENTENCE, summary=SENTENCES, what=SENTENCES,
    number={"anyOf": [_object(value=TEXT, meaning=TEXT, claims=IDS), {"type": "null"}]})})


# ---------- Kiểm từng tin ----------

def sentences(story: dict, name: str) -> list[dict]:
    value = story[name]
    return value if isinstance(value, list) else [value]


def claims_used(story: dict) -> list[str]:
    """Mã các khẳng định tin này dẫn, theo thứ tự xuất hiện."""
    cited = [i for name in SENTENCE_FIELDS for sentence in sentences(story, name) for i in sentence["claims"]]
    return list(dict.fromkeys(cited + (story["number"] or {"claims": []})["claims"]))


def quoted_docs(claim: dict, docs: dict[str, dict]) -> list[tuple[str, dict]]:
    """Các cặp (câu trích, bài) của một khẳng định."""
    candidate = claim["id"].rpartition(":")[0]
    return [(e["quote"], docs[f"{candidate}:{e['doc_id']}"]) for e in claim["evidence"]]


def said_by(entry: dict, doc: dict) -> str:
    """Tên nguồn của một câu trích, kèm tên bên được thuật lại lời nếu có."""
    who = entry.get("stated_by")
    return f"{doc['source']} (thuật lại lời {who})" if who else doc["source"]


def story_items(story: dict, claims: dict[str, dict], docs: dict[str, dict], events: dict[str, list[str]]) -> list[str]:
    """Mã tin thô của một tin: bài được trích đứng trước, rồi tới các bài còn lại của những sự kiện tin này dùng."""
    used = [claims[i] for i in claims_used(story)]
    quoted = [doc["item_id"] for claim in used for _, doc in quoted_docs(claim, docs) if doc["item_id"]]
    whole = [i for claim in used for i in events[claim["id"].rpartition(":")[0]]]
    return list(dict.fromkeys(quoted + whole))


def source_count(story: dict, claims: dict[str, dict], docs: dict[str, dict], events: dict[str, list[str]], by_id: dict[str, dict]) -> int:
    """Điểm nóng của một tin: số tổ chức đưa các sự kiện tin này dùng, đếm trên tin đã thu thập."""
    return build_issue.source_count([by_id[i] for i in story_items(story, claims, docs, events) if i in by_id])


def field_text(story: dict, name: str) -> str:
    """Chữ của một trường đúng như sẽ nằm trong bản nháp."""
    if name in SENTENCE_FIELDS:
        return " ".join(x["text"].strip() for x in sentences(story, name))
    return story[name].strip()


def length_problems(story: dict) -> list[str]:
    """Các trường dài quá mức. Lỗi loại này được nhờ sửa một lần, nhưng không làm tin bị loại."""
    return [f"{name}: dài {len(text)} ký tự, tối đa {limit}. Viết gọn lại, giữ nguyên ý và mã khẳng định."
            for name, limit in LIMITS.items() if len(text := field_text(story, name)) > limit]


def check_story(story: dict, claims: dict[str, dict], docs: dict[str, dict], fields: list[str]) -> list[str]:
    """Các lỗi của một tin. Danh sách rỗng nghĩa là tin dùng được."""
    problems = []
    used = claims_used(story)

    def check_numbers(name: str, text: str, ids: list[str]) -> None:
        quotes = [(quote, check.doc_lang(doc)) for i in ids if i in claims for quote, doc in quoted_docs(claims[i], docs)]
        missing = numcheck.missing_numbers(text, quotes)
        if missing:
            problems.append(f"{name}: số {', '.join(dict.fromkeys(missing))} không có trong câu trích được dẫn (\"{text}\").")

    unknown = [i for i in used if i not in claims]
    if unknown:
        problems.append(f"Dẫn mã khẳng định không có trong danh sách: {', '.join(unknown)}.")
    for name in SENTENCE_FIELDS:
        found = [x for x in sentences(story, name) if x["text"].strip()]
        if not found:
            problems.append(f"{name}: không có câu nào.")
        for sentence in found:
            if sentence["claims"]:
                check_numbers(name, sentence["text"], sentence["claims"])
            else:
                problems.append(f"{name}: câu không dẫn khẳng định nào (\"{sentence['text']}\").")
    for name in PLAIN_FIELDS:
        if story[name].strip():
            check_numbers(name, story[name], used)
        else:
            problems.append(f"{name}: đang để trống.")
    number = story["number"]
    if number:
        if len(number["value"].strip()) > build_issue.NUMBER_MAX:
            problems.append(f"number.value \"{number['value']}\" dài quá {build_issue.NUMBER_MAX} ký tự, hãy chuyển bớt sang meaning.")
        if not number["value"].strip() or not number["meaning"].strip():
            problems.append("number: cần có cả value và meaning, không thì để null.")
        # Ghép lại rồi mới đọc, vì đơn vị hay nằm ở đầu meaning.
        check_numbers("number", f"{number['value']} {number['meaning']}", number["claims"])
    if any(claims[i]["label"] == "theo_cong_bo" for i in used if i in claims):
        if not ATTRIBUTION.search(" ".join(x["text"] for x in sentences(story, "what"))):
            problems.append("what: có dùng khẳng định theo_cong_bo nên phải viết rõ ai công bố, ví dụ \"Theo OpenAI, ...\".")
    if not 0 <= story["field"] < len(fields):
        problems.append(f"field phải từ 0 đến {len(fields) - 1}.")
    return problems


# ---------- Bản nháp ----------

def to_editorial(stories: list[dict], claims: dict[str, dict], docs: dict[str, dict], fields: list[str],
                 events: dict[str, list[str]]) -> dict:
    """Đổi các tin đã đạt sang đúng khuôn data/editorial. Thứ tự tin giữ nguyên; tin chính là tin đứng đầu, do bước build đánh dấu."""
    out = []
    for position, story in enumerate(stories):
        used = [claims[i] for i in claims_used(story)]
        quoted = [doc for claim in used for _, doc in quoted_docs(claim, docs)]
        extra = {d["url"]: d["source"] for d in quoted if not d["item_id"]}
        entry = {"id": position + 1, "field": story["field"]}
        entry |= {"short": story["short"], "title": story["title"]}
        entry |= {name: field_text(story, name) for name in SENTENCE_FIELDS}
        if story["number"]:
            entry["number"] = {"value": story["number"]["value"], "meaning": story["number"]["meaning"]}
        # Mọi bài của sự kiện, không chỉ bài được trích: trang đếm số nguồn đưa tin từ danh sách này.
        entry["items"] = story_items(story, claims, docs, events)
        entry["verification"] = {"confidence": check.lowest(check.LEVEL[c["label"]] for c in used),
                                 "claims_used": [c["id"] for c in used],
                                 "extra_sources": [{"url": url, "source": source} for url, source in extra.items()]}
        out.append(entry)
    return {"fields": fields, "numberOrder": [s["id"] for s in out if "number" in s], "stories": out}


# ---------- Hỏi Claude ----------

def _prompt(week: str, candidates: list[dict], claims: dict[str, dict], docs: dict[str, dict], fields: list[str],
            heat: dict[str, int]) -> str:
    events = []
    for candidate in sorted(candidates, key=lambda c: -heat[c["id"]]):  # sự kiện nhiều nguồn đưa nhất đứng đầu
        field = candidate["field"]
        lines = [f"Sự kiện: {candidate['event']} ({heat[candidate['id']]} nguồn đưa tin, độ tin cậy {candidate['confidence']}"
                 + (f", lĩnh vực gợi ý {field})" if field is not None else ")")]
        if candidate["notes"]:
            lines.append(f"Ghi chú: {candidate['notes']}")
        for claim in (c for c in candidate["claims"] if c["id"] in claims):
            lines.append(f"- [{claim['id']}] ({claim['label']}, {claim['kind']}) {claim['text']}")
            lines += [f"    {said_by(entry, doc)}: \"{quote}\""
                      for entry, (quote, doc) in zip(claim["evidence"], quoted_docs(claim, docs))]
        events.append("\n".join(lines))
    parts = [f"Tuần {week}.",
             "Lĩnh vực (`field`):\n" + "\n".join(f"{i}. {name}" for i, name in enumerate(fields)),
             "Các sự kiện đã kiểm chứng, xếp theo số nguồn đưa tin:\n" + as_data("su_kien", "\n\n".join(events))]
    previous = store.previous_editorial(week)
    if previous:
        keys = ("short", "title", "headline", "summary", "what")
        sample = [{key: story[key] for key in keys if key in story} for story in previous["stories"][:3]]
        parts.append("Vài tin của tuần trước, chỉ để học văn phong:\n"
                     + as_data("tuan_truoc", json.dumps(sample, ensure_ascii=False, indent=1)))
    return "\n\n".join(parts)


def _fix_prompt(prompt: str, bad: list[tuple[dict, list[str]]]) -> str:
    reports = [f"Tin {n}:\n{json.dumps(story, ensure_ascii=False, indent=1)}\nLỗi:\n" + "\n".join(f"- {p}" for p in problems)
               for n, (story, problems) in enumerate(bad, 1)]
    return (prompt + "\n\nBạn đã viết các tin dưới đây và chương trình kiểm tra báo lỗi. Hãy sửa đúng các lỗi đó, giữ nguyên phần còn lại. "
            f"Trả về đúng {len(bad)} tin, theo đúng thứ tự này, không viết thêm tin khác.\n" + as_data("tin_loi", "\n\n".join(reports)))


def run(week: str, llm) -> dict:
    """Trả về bản nháp, các tin còn lỗi và cảnh báo. Không ghi file."""
    raw, evidence, verification = (store.load(kind, week) for kind in ("raw", "evidence", "verification"))
    if verification["evidence_id"] != store.fingerprint(evidence):
        raise store.MissingFile("Bằng chứng đã đổi sau lần kiểm chứng gần nhất. Chạy trước: "
                                + store.MADE_BY["verification"].format(week))
    fields = store.fields(week)
    docs = {f"{c['id']}:{d['doc_id']}": d for c in evidence["candidates"] for d in c["docs"]}
    candidates = [c for c in verification["candidates"] if c["confidence"] != "thap"]
    claims = {claim["id"]: claim for c in candidates for claim in c["claims"] if claim["label"] in USABLE_LABELS}
    warnings = []
    if not verification["complete"]:
        warnings.append("Bước verify dừng giữa chừng nên tuần này chưa kiểm chứng hết ứng viên.")
    by_id = {it["id"]: it for it in raw["items"]}
    events = {c["id"]: c["item_ids"] for c in candidates}
    heat = {c: build_issue.source_count([by_id[i] for i in ids if i in by_id]) for c, ids in events.items()}
    result = {"draft": None, "stories": [], "sources": [], "rejected": [], "warnings": warnings}
    if not claims:
        warnings.append("Không có khẳng định nào đủ tin cậy để viết bản nháp.")
        return result

    system, prompt = load_prompt("summarize"), _prompt(week, candidates, claims, docs, fields, heat)

    def write(name: str, text: str) -> list[dict]:
        return llm.ask(name, system, text, SCHEMA, effort="high", max_tokens=64000)["stories"]

    try:
        try:
            stories = write("summarize", prompt)
        except Refused as exc:
            # Hay gặp nhất với tin tấn công mạng. Bỏ lĩnh vực đó để không mất cả tuần.
            security = fields.index(SECURITY_FIELD) if SECURITY_FIELD in fields else None
            left_out = [c for c in candidates if c["field"] is not None and c["field"] == security]
            candidates = [c for c in candidates if c not in left_out]
            claims = {i: claim for i, claim in claims.items() if any(claim in c["claims"] for c in candidates)}
            if not left_out or not claims:
                raise
            warnings.append(f"{exc} Bản nháp được viết lại mà không có các tin an ninh mạng sau, người biên tập cần tự viết: "
                            + "; ".join(c["event"] for c in left_out) + ".")
            prompt = _prompt(week, candidates, claims, docs, fields, heat)
            stories = write("summarize-safe", prompt)
    except STOP_THE_RUN:
        raise
    except LLMError as exc:
        warnings.append(f"Không viết được bản nháp: {exc}")
        return result

    def problems_of(story: dict) -> list[str]:
        return check_story(story, claims, docs, fields)

    problems = [problems_of(story) for story in stories]  # lỗi làm tin bị loại
    too_long = [length_problems(story) for story in stories]  # lỗi chỉ cần viết gọn lại
    bad = [n for n in range(len(stories)) if problems[n] or too_long[n]]
    if bad:
        LOG.info(f"{len(bad)}/{len(stories)} tin cần sửa, đang nhờ Claude sửa một lần.")
        try:
            fixed = write("summarize-fix", _fix_prompt(prompt, [(stories[n], problems[n] + too_long[n]) for n in bad]))
        except STOP_THE_RUN:
            raise
        except LLMError as exc:
            fixed = []
            warnings.append(f"Không sửa được các tin lỗi: {exc}")
        if len(fixed) == len(bad):  # lệch số lượng thì không biết tin nào ứng với tin nào, giữ bản cũ cho người sửa
            for n, story in zip(bad, fixed):
                found = problems_of(story)
                if found and not problems[n]:
                    continue  # bản viết gọn lại làm hỏng nội dung: giữ bản dài cho người duyệt tự cắt
                stories[n], problems[n], too_long[n] = story, found, length_problems(story)

    def sources_of(story: dict) -> int:
        return source_count(story, claims, docs, events, by_id)

    # Tin nhiều nguồn đưa nhất lên đầu và là tin chính. Bằng số nguồn thì giữ thứ tự Claude viết.
    good = sorted((story for story, found in zip(stories, problems) if not found), key=lambda story: -sources_of(story))
    result["stories"], result["sources"] = good, [sources_of(story) for story in good]
    result["rejected"] = [{"story": story, "problems": found} for story, found in zip(stories, problems) if found]
    warnings += [f"Tin \"{story['title'].strip()}\" còn dài quá mức, người duyệt cần cắt bớt. {' '.join(long)}"
                 for story, found, long in zip(stories, problems, too_long) if long and not found]
    if not good:
        warnings.append("Không có tin nào đạt kiểm tra.")
        return result
    if len(good) < MIN_STORIES:
        warnings.append(f"Bản nháp chỉ có {len(good)} tin, ít hơn mức {MIN_STORIES} tin mong muốn.")
    draft = to_editorial(good, claims, docs, fields, events)
    try:
        build_issue.build_issue(raw, draft)
        result["draft"] = draft
    except build_issue.IssueError as exc:
        warnings.append(str(exc))
    return result
