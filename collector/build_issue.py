"""Dựng số bản tin cho trang web từ tin đã thu thập.

Hai bước, chạy theo thứ tự:

  python collector/build_issue.py shortlist   Gợi ý tin đáng chú ý trong tuần, ghi vào data/shortlist/
  python collector/build_issue.py build       Ghép bản biên tập với tin gốc, ghi ra web/issue.js

Bản biên tập (data/editorial/week-<tuần>.json) do người viết: chọn tin, xếp mức ưu tiên,
viết "vì sao quan trọng" và "FPT nên làm gì". Mỗi tin trong đó trỏ tới mã các tin gốc.
Bước build lấy số nguồn, tên nguồn và link bài từ tin gốc, nên trang luôn khớp với dữ liệu thu thập.

Chỉ dùng thư viện chuẩn của Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RANK_WEIGHT = {"A": 5, "B": 4, "C": 3, "D": 2, "E": 1}
PAPER_SOURCES = ("arXiv", "Hugging Face")
WEEKDAYS = ["thứ hai", "thứ ba", "thứ tư", "thứ năm", "thứ sáu", "thứ bảy", "chủ nhật"]
STOPWORDS = set("""
the a an of to in for and on with is are as at by from its it that this be how why what new says say after over into
your you will has have was more than but not can about up out their his her who which just now get gets amid may could
và của là có cho các một những được trong với khi đã sẽ để từ về tại này đó như trên vào ra bị do không người năm nhiều
hơn đến cũng sau theo vì hay thì mà lên còn đang
""".split())


class IssueError(ValueError):
    """Bản biên tập có lỗi mà người viết cần sửa."""


# ---------- Đọc dữ liệu ----------

def raw_path(week_id: str) -> Path:
    return ROOT / "data" / "raw" / f"week-{week_id}.json"


def editorial_path(week_id: str) -> Path:
    return ROOT / "data" / "editorial" / f"week-{week_id}.json"


def load_json(path: Path, what: str) -> dict:
    if not path.exists():
        raise IssueError(f"Chưa có {what}: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise IssueError(f"{what} không phải JSON hợp lệ ({path}): {err}") from err


def is_paper(item: dict) -> bool:
    return item["source"].startswith(PAPER_SOURCES)


# ---------- Gợi ý tin ----------

def title_tokens(title: str) -> set[str]:
    words = re.findall(r"\w+", title.lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS and not w.isdigit()}


def cluster_news(items: list[dict], threshold: float = 0.45, min_shared: int = 3) -> list[list[dict]]:
    """Gộp các bài có tiêu đề gần giống nhau thành một cụm. Chỉ để gợi ý, người biên tập quyết định cuối cùng."""
    tokens = [title_tokens(it["title"]) for it in items]
    parent = list(range(len(items)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            shared = len(tokens[i] & tokens[j])
            if shared >= min_shared and shared / len(tokens[i] | tokens[j]) >= threshold:
                parent[find(j)] = find(i)
    groups: dict[int, list[dict]] = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), []).append(it)
    return list(groups.values())


def cluster_score(cluster: list[dict]) -> int:
    """Điểm của cụm: cộng hạng uy tín của từng nguồn khác nhau đưa tin."""
    ranks = {it["source"]: it["rank"] for it in cluster}
    return sum(RANK_WEIGHT.get(rank, 1) for rank in ranks.values())


def build_shortlist(raw: dict, top: int = 60) -> dict:
    items = raw["items"]
    news = [it for it in items if not is_paper(it) and it["source"] != "CISA KEV"]
    clusters = sorted(cluster_news(news), key=lambda c: (-cluster_score(c), -len(c), c[0]["title"]))
    brief = lambda it: {"id": it["id"], "source": it["source"], "group": it["group"], "title": it["title"],
                        "published_date": it["published_date"], "source_url": it["source_url"]}
    voted = [it for it in items if (it.get("extra") or {}).get("upvotes") is not None]
    voted.sort(key=lambda it: -it["extra"]["upvotes"])
    return {
        "week": raw["week"],
        "note": "Gợi ý tự động theo số nguồn và hạng uy tín. Người biên tập chọn và viết lại trong data/editorial/.",
        "news": [{"score": cluster_score(c), "sources": sorted({it["source"] for it in c}), "items": [brief(it) for it in c]}
                 for c in clusters[:top]],
        "papers": [dict(brief(it), upvotes=it["extra"]["upvotes"]) for it in voted[:15]],
        "exploited_vulnerabilities": [dict(brief(it), **it.get("extra", {})) for it in items if it["source"] == "CISA KEV"],
    }


# ---------- Dựng số bản tin ----------

STORY_TEXT = ("short", "title", "what", "why", "todo")
NUMBER_MAX = 10  # con số dài hơn sẽ tràn ô ở tab Con số


def build_issue(raw: dict, editorial: dict) -> dict:
    """Ghép bản biên tập với tin gốc. Báo lỗi rõ ràng nếu bản biên tập sai."""
    errors: list[str] = []
    by_id = {it["id"]: it for it in raw["items"]}
    fields, priorities = editorial.get("fields") or [], editorial.get("priorities") or []
    if not fields or not priorities:
        errors.append("Thiếu danh sách fields hoặc priorities.")
    stories, seen_ids = [], set()
    for pos, entry in enumerate(editorial.get("stories") or [], 1):
        label = f"Tin thứ {pos} (id {entry.get('id')})"
        if not isinstance(entry.get("id"), int) or entry["id"] in seen_ids:
            errors.append(f"{label}: id phải là số nguyên và không trùng.")
        seen_ids.add(entry.get("id"))
        for key in STORY_TEXT:
            if not str(entry.get(key) or "").strip():
                errors.append(f"{label}: thiếu {key}.")
        if not isinstance(entry.get("field"), int) or not 0 <= entry["field"] < len(fields):
            errors.append(f"{label}: field phải từ 0 đến {len(fields) - 1}.")
        if not isinstance(entry.get("priority"), int) or not 0 <= entry["priority"] < len(priorities):
            errors.append(f"{label}: priority phải từ 0 đến {len(priorities) - 1}.")
        number = entry.get("number")
        if number is not None:
            value = str((number or {}).get("value") or "").strip()
            if not value or not str((number or {}).get("meaning") or "").strip():
                errors.append(f"{label}: number cần có value và meaning.")
            elif len(value) > NUMBER_MAX:
                errors.append(f"{label}: number.value \"{value}\" dài quá {NUMBER_MAX} ký tự, hãy chuyển đơn vị sang meaning.")
        item_ids = entry.get("items") or []
        if not item_ids:
            errors.append(f"{label}: cần ít nhất một mã tin gốc trong items.")
        missing = [i for i in item_ids if i not in by_id]
        if missing:
            errors.append(f"{label}: không tìm thấy tin gốc {', '.join(missing)} trong tuần {raw.get('week')}.")
        sources = [by_id[i] for i in item_ids if i in by_id]
        sources.sort(key=lambda it: -RANK_WEIGHT.get(it["rank"], 1))  # nguồn uy tín lên trước, còn lại giữ thứ tự người viết
        names = list(dict.fromkeys(it["source"] for it in sources))
        firsts = [next(it for it in sources if it["source"] == name) for name in names]
        sources = firsts + [it for it in sources if it not in firsts]  # mỗi nguồn một bài trước, rồi mới tới bài thứ hai
        story = {k: v for k, v in entry.items() if k != "items"}
        story["sources"] = len(names)
        story["from"] = ", ".join(names)
        story["links"] = [{"source": it["source"], "title": it["title"], "url": it["source_url"]} for it in sources]
        stories.append(story)
    if not stories:
        errors.append("Bản biên tập chưa có tin nào.")
    leads = [s.get("id") for s in stories if s.get("lead")]
    if len(leads) != 1:
        errors.append(f"Cần đúng một tin có lead: true, hiện có {len(leads)}.")
    numbered = {s.get("id") for s in stories if s.get("number")}
    for story_id in editorial.get("numberOrder") or []:
        if story_id not in numbered:
            errors.append(f"numberOrder có id {story_id} nhưng tin đó không có number.")
    if errors:
        raise IssueError("Bản biên tập có lỗi:\n- " + "\n- ".join(errors))

    _, week_end = collect.week_bounds(raw["week"])
    updated = datetime.fromisoformat(raw["updated_at"]).astimezone(collect.VN_TZ)
    issue = {
        "name": "FPT Tech Pulse",
        "week": raw["week"],
        "meeting": f"Giao ban {WEEKDAYS[week_end.weekday()]}, {week_end:%d/%m/%Y}",
        "meetingShort": f"{WEEKDAYS[week_end.weekday()].capitalize()} {week_end:%d/%m}",
        "updated": f"{updated:%H:%M} ngày {updated:%d/%m/%Y}",
        "sources": f"{len(raw['items']):,} tin của {len({it['source'] for it in raw['items']})} nguồn".replace(",", "."),
        "note": "Nhận định và đề xuất là bản nháp, chờ QACI duyệt.",
    }
    issue.update(editorial.get("issue") or {})
    return {"issue": issue, "fields": fields, "priorities": priorities,
            "numberOrder": editorial.get("numberOrder") or [], "stories": stories}


HEADER = """/* File này do `python collector/build_issue.py build` tạo ra. Đừng sửa tay: lần chạy sau sẽ ghi đè.
   Muốn đổi nội dung, sửa data/editorial/week-<tuần>.json rồi chạy lại lệnh trên. */
"""


def write_issue_js(issue: dict, path: Path) -> None:
    path.write_text(HEADER + "window.FRONT_PAGE = " + json.dumps(issue, ensure_ascii=False, indent=2) + ";\n",
                    encoding="utf-8", newline="\n")


# ---------- Dòng lệnh ----------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dựng số bản tin cho trang web từ tin đã thu thập.")
    parser.add_argument("command", choices=["shortlist", "build"])
    parser.add_argument("--week", help="Tuần cần dựng, dạng 2026-W52. Mặc định là tuần hiện tại.")
    args = parser.parse_args(argv)
    week_id = args.week or collect.week_id_of(datetime.now(collect.VN_TZ))
    try:
        collect.week_bounds(week_id)
        raw = load_json(raw_path(week_id), "file tin đã thu thập")
        if args.command == "shortlist":
            out = ROOT / "data" / "shortlist" / f"week-{week_id}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            shortlist = build_shortlist(raw)
            out.write_text(json.dumps(shortlist, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
            print(f"Đã gợi ý {len(shortlist['news'])} cụm tin, {len(shortlist['papers'])} paper. File: {out}")
        else:
            issue = build_issue(raw, load_json(editorial_path(week_id), "bản biên tập"))
            out = ROOT / "web" / "issue.js"
            write_issue_js(issue, out)
            print(f"Đã dựng {len(issue['stories'])} tin cho tuần {week_id}. File: {out}")
    except (IssueError, ValueError) as err:
        print(err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
