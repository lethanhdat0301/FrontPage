"""Agent Crawl: chọn sự kiện đáng chú ý trong tin của tuần, tìm thêm nguồn, lấy toàn văn."""
from __future__ import annotations

import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
import build_issue  # noqa: E402
import check  # noqa: E402
import collect  # noqa: E402
import store  # noqa: E402
from fetch import fetch_fulltext, is_public_url  # noqa: E402
from llm import BudgetExceeded, LLMError, NoCredentials, Refused, ReplayMissing, as_data, load_prompt  # noqa: E402

LOG = logging.getLogger("tech_pulse")  # run_week.py bật để hiện tiến độ
PAPERS = 10
DOCS_PER_CANDIDATE = 6
EXTRA_SOURCES = 3
MIN_PER_FIELD = 4
STOP_THE_RUN = (BudgetExceeded, NoCredentials, ReplayMissing)
SECURITY_SOURCES = ("BleepingComputer", "The Hacker News", "arXiv cs.CR")
SAME_SITE = {"bbc.co.uk": "bbc.com"}

TRIAGE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["candidates"],
    "properties": {"candidates": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["item_ids", "field", "reason"],
        "properties": {"item_ids": {"type": "array", "items": {"type": "string"}},
                       "field": {"type": "integer"}, "reason": {"type": "string"}}}}},
}
SEARCH_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["articles"],
    "properties": {"articles": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["url", "publisher", "title", "published_date"],
        "properties": {"url": {"type": "string"}, "publisher": {"type": "string"}, "title": {"type": "string"},
                       "published_date": {"type": ["string", "null"]}}}}},
}


# ---------- Sàng lọc ----------

def arxiv_id(item: dict) -> str | None:
    known = (item.get("extra") or {}).get("arxiv_id")
    match = re.search(r"arxiv\.org/abs/([\w.\-/]+?)(?:v\d+)?$", item["source_url"])
    return known or (match[1] if match else None)


def _one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _triage_prompt(raw: dict, fields: list[str]) -> str:
    items = [it for it in raw["items"] if it["source"] != "CISA KEV"]
    lines = [" | ".join((it["id"], it["source"], it["rank"], _one_line(it["title"]), _one_line(it["summary"]))) for it in items]
    news = [it for it in items if not build_issue.is_paper(it)]
    clusters = [", ".join(it["id"] for it in group) for group in build_issue.cluster_news(news) if len(group) > 1]
    return "\n\n".join([
        f"Tuần {raw['week']}. Các lĩnh vực (dùng số thứ tự cho `field`):\n" + "\n".join(f"{i}. {f}" for i, f in enumerate(fields)),
        "Tin trong tuần, mỗi dòng: mã | nguồn | hạng uy tín | tiêu đề | tóm tắt\n" + as_data("tin_tuc", "\n".join(lines)),
        "Các cụm có tiêu đề gần giống nhau:\n" + ("\n".join(clusters) or "(không có)"),
    ])


def _merge(picks: list[dict], by_id: dict[str, dict]) -> list[dict]:
    """Bỏ mã không có thật, gộp các ứng viên chung tin."""
    merged: list[dict] = []
    for pick in picks:
        ids = {i for i in pick["item_ids"] if i in by_id}
        if not ids:
            continue
        touching = [m for m in merged if m["ids"] & ids]
        if touching:
            touching[0]["ids"] |= ids.union(*(m["ids"] for m in touching))
            merged = [m for m in merged if m not in touching[1:]]
        else:
            merged.append({"ids": ids, "field": pick["field"], "reason": pick["reason"]})
    return merged


def _take(chosen: list[dict], limit: int) -> list[dict]:
    """Giữ `limit` sự kiện, chia đều cho các lĩnh vực. Danh sách vào đây đã xếp sự kiện nhiều nguồn đưa nhất lên đầu.

    Lượt một lấy sự kiện đứng đầu của mỗi lĩnh vực, lượt hai lấy sự kiện thứ nhì, cho tới khi đủ số.
    Nhờ vậy một lần chạy thử với --limit nhỏ vẫn có tin của cả tuần, không chỉ của lĩnh vực đứng đầu danh sách.
    """
    if len(chosen) <= limit:
        return chosen
    by_field: dict[int, list[dict]] = {}
    for candidate in chosen:
        by_field.setdefault(candidate["field"], []).append(candidate)
    kept: list[int] = []
    for turn in range(max(map(len, by_field.values()), default=0)):
        kept += [id(queue[turn]) for queue in by_field.values() if turn < len(queue)]
    kept = kept[:max(limit, 0)]
    return [c for c in chosen if id(c) in kept]


def triage(raw: dict, llm, fields: list[str], limit: int, add: list[str]) -> tuple[list[dict], list[str]]:
    by_id = {it["id"]: it for it in raw["items"]}
    unknown = [i for i in add if i not in by_id]
    if unknown:
        raise ValueError(f"Mã tin không có trong tuần {raw['week']}: {', '.join(unknown)}")

    warnings = []
    try:
        answer = llm.ask("triage", load_prompt("triage"), _triage_prompt(raw, fields), TRIAGE_SCHEMA)
    except Refused as exc:
        # Hay gặp nhất với tin tấn công mạng. Bỏ các nguồn chuyên an ninh để không mất cả tuần.
        left = [it for it in raw["items"] if it["source"] not in SECURITY_SOURCES]
        if len(left) == len(raw["items"]):
            raise
        answer = llm.ask("triage-safe", load_prompt("triage"), _triage_prompt({**raw, "items": left}, fields), TRIAGE_SCHEMA)
        warnings.append(f"{exc} Tin của {', '.join(SECURITY_SOURCES)} chưa được xét. Tin nào cần thì thêm tay bằng --add.")
    merged = _merge(answer["candidates"], by_id)
    for candidate in merged:
        candidate["kind"] = "paper" if all(build_issue.is_paper(by_id[i]) for i in candidate["ids"]) else "news"
        if not 0 <= candidate["field"] < len(fields):
            candidate["field"] = 0
    # Tin nóng là tin nhiều nguồn cùng đưa. Bằng số nguồn thì giữ thứ tự Claude xếp.
    merged.sort(key=lambda c: -build_issue.source_count([by_id[i] for i in c["ids"]]))
    chosen = _take(merged, limit)
    warnings += [f"Lĩnh vực \"{name}\" chỉ có {count} ứng viên."
                 for i, name in enumerate(fields)
                 if (count := sum(c["field"] == i for c in chosen)) < MIN_PER_FIELD]

    owner = {i: c for c in chosen for i in c["ids"]}
    paper_owner = {arxiv_id(by_id[i]): c for i, c in owner.items() if arxiv_id(by_id[i])}

    def include(item: dict, kind: str, field: int | None, reason: str) -> None:
        paper = arxiv_id(item)
        home = owner.get(item["id"]) or (paper_owner.get(paper) if paper else None)
        if home is None:
            home = {"ids": set(), "field": field, "reason": reason, "kind": kind}
            chosen.append(home)
            if paper:
                paper_owner[paper] = home
        home["ids"].add(item["id"])
        owner[item["id"]] = home

    voted = [it for it in raw["items"] if (it.get("extra") or {}).get("upvotes") is not None]
    for item in sorted(voted, key=lambda it: -it["extra"]["upvotes"])[:PAPERS]:
        include(item, "paper", None, "Paper được cộng đồng bình chọn nhiều")
    security = fields.index("An ninh mạng") if "An ninh mạng" in fields else None
    for item in raw["items"]:
        if item["source"] == "CISA KEV":
            include(item, "kev", security, "Lỗ hổng đang bị khai thác, theo CISA")
    for item_id in add:
        include(by_id[item_id], "manual", None, "QACI thêm tay")

    order = {it["id"]: n for n, it in enumerate(raw["items"])}
    return [{"id": min(c["ids"]), "item_ids": sorted(c["ids"], key=order.get), "field": c["field"],
             "reason": c["reason"], "kind": c["kind"]} for c in chosen], warnings


# ---------- Tài liệu ----------

def _site(url: str) -> str:
    """Tên miền gốc, để www.bbc.com và news.bbc.co.uk là một nơi."""
    labels = (urlsplit(url).hostname or "").lower().split(".")
    size = 3 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in ("co", "com", "org", "gov", "edu", "net") else 2
    site = ".".join(labels[-size:])
    return SAME_SITE.get(site, site)


def _pick_items(items: list[dict]) -> list[dict]:
    """Tối đa 6 bài: mỗi nguồn một bài trước, nguồn hạng cao trước."""
    ranked = sorted(items, key=lambda it: -build_issue.RANK_WEIGHT.get(it["rank"], 1))
    seen, first, rest = set(), [], []
    for item in ranked:
        (rest if item["source"] in seen else first).append(item)
        seen.add(item["source"])
    return (first + rest)[:DOCS_PER_CANDIDATE]


def _doc(number: int, item: dict) -> dict:
    paper = arxiv_id(item)
    return {"doc_id": f"d{number}", "item_id": item["id"], "url": item["source_url"], "title": item["title"],
            "summary": item["summary"], "published_date": item["published_date"], "source": item["source"],
            "org": item["org"], "rank": item["rank"], "found_by": "collector", "arxiv_id": paper,
            "fulltext": "", "fulltext_status": "feed_only" if item["source"] == "CISA KEV" else "failed", "error": None}


def _search(candidate: dict, week: str, llm, trusted: set[str], official: set[str], community: set[str]) -> dict:
    start, end = collect.week_bounds(week)
    known = "\n".join(f"- {d['source']} ({d['published_date']}): {d['title']}\n  {d['summary']}\n  {d['url']}" for d in candidate["docs"])
    # Danh sách lấy từ đúng file mà bước kiểm chứng dùng để đếm nguồn, để prompt và code không lệch nhau.
    user = (f"Tuần {start:%Y-%m-%d} đến {end - timedelta(days=1):%Y-%m-%d}. Các bài đã có về sự kiện:\n" + as_data("bai_da_co", known)
            + "\n\nCác trang được tính là nguồn độc lập:\n" + ", ".join(sorted(trusted))
            + "\n\nTrang chính thức của hãng và tổ chức (lấy công bố gốc, không tính là nguồn độc lập):\n" + ", ".join(sorted(official))
            + "\n\nBản tin, blog cá nhân và cộng đồng (chỉ để tham khảo, không tính là nguồn độc lập):\n" + ", ".join(sorted(community)))
    return llm.ask(f"search-{candidate['id']}", load_prompt("search"), user, SEARCH_SCHEMA, effort="low", search_uses=EXTRA_SOURCES)


def _add_found(candidate: dict, articles: list[dict], allowed, official: set[str] = frozenset(), community: set[str] = frozenset()) -> None:
    sites = {_site(d["url"]) for d in candidate["docs"]}
    added = 0
    for article in articles:
        site = _site(article["url"])
        if added == EXTRA_SOURCES or site in sites or not allowed(article["url"]):
            continue
        sites.add(site)
        added += 1
        candidate["docs"].append({
            "doc_id": f"d{len(candidate['docs']) + 1}", "item_id": None, "url": article["url"], "title": article["title"],
            "summary": "", "published_date": article["published_date"], "source": article["publisher"],
            "org": article["publisher"], "rank": "D" if check.is_trusted(article["url"], official) else "E" if check.is_trusted(article["url"], community) else "?",
            "found_by": "search", "arxiv_id": None,
            "fulltext": "", "fulltext_status": "failed", "error": None})


def run(week: str, llm, *, limit: int = 50, add=(), replay: bool = False, force: bool = False, fetcher=fetch_fulltext) -> dict:
    """Chọn ứng viên, tìm thêm nguồn, lấy toàn văn. `replay` dùng lại nguyên bằng chứng đã ghi của lần chạy trọn gần nhất."""
    if replay:
        evidence = store.load("recording", week)
        store.save("evidence", week, evidence)
        LOG.info(f"Phát lại {len(evidence['candidates'])} ứng viên đã ghi, bỏ qua --limit và --add.")
        return evidence
    raw = store.load("raw", week)
    fields = store.fields(week)
    old: dict[str, dict] = {}
    for kind in ("recording", "evidence"):
        if store.path(kind, week).exists() and not force:
            old |= {d["url"]: d for c in store.load(kind, week)["candidates"] for d in c["docs"] if d["fulltext_status"] == "ok"}

    candidates, warnings = triage(raw, llm, fields, limit, list(add))
    by_id = {it["id"]: it for it in raw["items"]}
    for candidate in candidates:
        items = _pick_items([by_id[i] for i in candidate["item_ids"]])
        candidate["docs"] = [_doc(n, item) for n, item in enumerate(items, 1)]
    LOG.info(f"Đã chọn {len(candidates)} ứng viên.")

    def search(candidate: dict) -> str | None:
        try:
            found = _search(candidate, week, llm, readable, official, community)
        except STOP_THE_RUN:
            raise
        except LLMError as exc:
            return f"Không tìm thêm được nguồn cho \"{candidate['docs'][0]['title']}\": {exc}"
        # Trang ngoài cả hai danh sách không được dùng, nên không tải về và không tốn tiền kiểm chứng.
        independent = [a for a in found["articles"] if check.is_trusted(a["url"], readable)]
        announced = [a for a in found["articles"] if a not in independent and check.is_trusted(a["url"], official)]
        talked = [a for a in found["articles"] if a not in independent + announced and check.is_trusted(a["url"], community)]
        candidate["search"] = {"returned": len(found["articles"]),
                               "outside_trusted": len(found["articles"]) - len(independent) - len(announced) - len(talked)}
        # Bài của báo đứng trước. Công bố gốc và bản tin mỗi loại chỉ lấy một bài, để không chiếm chỗ của nguồn độc lập.
        _add_found(candidate, independent + announced[:1] + talked[:1], is_public_url, official, community)
        return None

    trusted, official, community = check.load_trusted(), check.load_official(), check.load_community()
    # Bài do bộ thu thập lấy về từ các trang này vẫn được tính. Chỉ bước tìm thêm là không lấy, vì chương trình không mở được trang.
    readable = {site for site in trusted if not check.is_trusted(f"https://{site}/", check.load_unreadable())}
    lonely = [c for c in candidates if c["kind"] in ("news", "manual") and len({d["org"] for d in c["docs"]}) == 1]
    with ThreadPoolExecutor(max_workers=4) as pool:
        warnings += [w for w in pool.map(search, lonely) if w]
    kept = sum(d["found_by"] == "search" for c in lonely for d in c["docs"])
    outside = sum(c.get("search", {}).get("outside_trusted", 0) for c in lonely)
    LOG.info(f"Đã tìm thêm nguồn cho {len(lonely)} ứng viên chỉ có một tổ chức đưa tin: nhận {kept} bài, "
             f"bỏ {outside} bài ở trang ngoài danh sách.")

    def fill(doc: dict) -> None:
        saved = old.get(doc["url"])
        if saved:
            result = {key: saved[key] for key in ("fulltext", "fulltext_status", "error")}
        else:
            result = fetcher(f"https://arxiv.org/abs/{doc['arxiv_id']}" if doc["arxiv_id"] else doc["url"])
        doc.update(result)

    docs = [d for c in candidates for d in c["docs"] if d["fulltext_status"] != "feed_only"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(fill, docs))
    LOG.info(f"Lấy được toàn văn {sum(d['fulltext_status'] == 'ok' for d in docs)}/{len(docs)} bài.")

    evidence = {"week": week, "candidates": candidates, "warnings": warnings}
    store.save("evidence", week, evidence)
    return evidence
