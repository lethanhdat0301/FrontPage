"""Thu thập tin từ các nguồn ưu tiên của FPT Tech Pulse.

Chạy:  python collector/collect.py
Kết quả: data/raw/week-<năm>-W<tuần>.json (tuần tính từ thứ 2 đến chủ nhật, giờ Việt Nam).

Chạy nhiều lần trong tuần thì tin mới được gộp vào file của tuần, không bị trùng.
Chỉ dùng thư viện chuẩn của Python 3.10+, không cần cài thêm gì.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

VN_TZ = timezone(timedelta(hours=7))
USER_AGENT = "Mozilla/5.0 (compatible; TechPulseCollector/1.0)"
TIMEOUT = 30
TITLE_MAX = 300
SUMMARY_MAX = 600
HERE = Path(__file__).resolve().parent


# ---------- Tuần ----------

def week_id_of(moment: datetime) -> str:
    iso = moment.astimezone(VN_TZ).isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def week_bounds(week_id: str) -> tuple[datetime, datetime]:
    """Trả về [thứ 2 00:00, thứ 2 tuần sau 00:00) theo giờ Việt Nam."""
    m = re.fullmatch(r"(\d{4})-W(\d{2})", week_id)
    if not m:
        raise ValueError(f"Tuần phải có dạng 2026-W52, nhận được: {week_id!r}")
    monday = date.fromisocalendar(int(m[1]), int(m[2]), 1)
    start = datetime(monday.year, monday.month, monday.day, tzinfo=VN_TZ)
    return start, start + timedelta(days=7)


# ---------- Chuẩn hóa ----------

def parse_date(text: str | None) -> datetime | None:
    """Đọc ngày ở các dạng mà feed hay dùng. Không đọc được thì trả về None."""
    if not text:
        return None
    text = text.strip()
    parsed = None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        pass
    if parsed is None:
        try:
            parsed = parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            pass
    if parsed is None:
        # Tuổi Trẻ dùng dạng "12/23/2026 8:17:00 AM", giờ Việt Nam.
        try:
            parsed = datetime.strptime(text, "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=VN_TZ)
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def clean_text(raw: str | None, limit: int) -> str:
    """Bỏ thẻ HTML, giải mã ký tự, gộp khoảng trắng, cắt bớt nếu quá dài."""
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def normalize_url(url: str) -> str:
    url = url.strip()
    arxiv = re.search(r"arxiv\.org/abs/([\w.\-/]+?)(?:v\d+)?$", url)
    if arxiv:
        return f"https://arxiv.org/abs/{arxiv[1]}"
    # Bỏ tham số theo dõi (utm_*, at_*) để cùng một bài không thành hai tin.
    parts = urlsplit(url)
    if parts.query:
        kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                if not k.lower().startswith(("utm_", "at_"))]
        url = urlunsplit(parts._replace(query=urlencode(kept)))
    return url


def item_id(url: str, source: str, title: str) -> str:
    key = url or f"{source}|{title}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


# ---------- Đọc feed ----------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_feed(data: bytes) -> list[dict]:
    """Đọc RSS 2.0, Atom và RDF. Trả về danh sách {title, url, summary, published, announce_type}."""
    data = data.lstrip()
    if data[:15].lower().startswith((b"<!doctype html", b"<html")):
        raise ValueError("Nguồn trả về trang HTML thay vì feed (có thể đang chặn truy cập tự động)")
    root = ET.fromstring(data)
    entries = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        fields: dict[str, str] = {}
        link = None
        fallback_link = None
        for child in el:
            name = _local(child.tag)
            if name == "link":
                href = child.get("href")
                if href:
                    if child.get("rel", "alternate") == "alternate" and not link:
                        link = href
                    fallback_link = fallback_link or href
                elif child.text and not link:
                    link = child.text.strip()
            elif name not in fields:
                fields[name] = "".join(child.itertext())
        if not link:
            link = fallback_link
        if not link:
            for key in ("guid", "id"):
                value = fields.get(key, "").strip()
                if value.startswith("http"):
                    link = value
                    break
        summary = next((fields[k] for k in ("description", "summary", "encoded", "content") if fields.get(k)), "")
        published = next((fields[k] for k in ("pubDate", "published", "updated", "date") if fields.get(k)), None)
        entries.append({
            "title": fields.get("title", ""),
            "url": link or "",
            "summary": summary,
            "published": published,
            "announce_type": fields.get("announce_type", "").strip() or None,
        })
    return entries


def parse_hf_papers(data: bytes) -> list[dict]:
    entries = []
    for row in json.loads(data):
        paper = row.get("paper", {})
        if not paper.get("id"):
            continue
        entries.append({
            "title": row.get("title") or paper.get("title", ""),
            "url": f"https://huggingface.co/papers/{paper['id']}",
            "summary": paper.get("summary", ""),
            "published": row.get("publishedAt") or paper.get("publishedAt"),
            "extra": {"upvotes": paper.get("upvotes"), "arxiv_id": paper["id"]},
        })
    return entries


def parse_cisa_kev(data: bytes) -> list[dict]:
    entries = []
    for vuln in json.loads(data).get("vulnerabilities", []):
        cve = vuln.get("cveID", "")
        entries.append({
            "title": f"{cve}: {vuln.get('vulnerabilityName', '')}",
            "url": f"https://nvd.nist.gov/vuln/detail/{cve}",
            "summary": vuln.get("shortDescription", ""),
            "published": vuln.get("dateAdded"),
            "extra": {
                "vendor": vuln.get("vendorProject"),
                "product": vuln.get("product"),
                "ransomware": vuln.get("knownRansomwareCampaignUse"),
            },
        })
    return entries


PARSERS = {"feed": parse_feed, "hf_papers": parse_hf_papers, "cisa_kev": parse_cisa_kev}


# ---------- Tải ----------

def fetch(url: str, retries: int = 1) -> bytes:
    request = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, */*",
    })
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                data = response.read()
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            return data
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2)
    raise last_error  # type: ignore[misc]


def collect_source(source: dict) -> tuple[list[dict], str | None]:
    """Tải và đọc một nguồn. Lỗi của một nguồn không làm dừng các nguồn khác."""
    try:
        parser = PARSERS[source["type"]]
        entries = parser(fetch(source["url"]))
    except Exception as exc:  # noqa: BLE001 - ghi lại mọi lỗi của nguồn vào báo cáo
        return [], f"{type(exc).__name__}: {exc}"
    skip = set(source.get("skip_announce_types", []))
    if skip:
        entries = [e for e in entries if e.get("announce_type") not in skip]
    return entries, None


# ---------- Gộp ----------

def build_items(source: dict, entries: list[dict], start: datetime, end: datetime, now: datetime) -> list[dict]:
    """Chuẩn hóa tin của một nguồn và chỉ giữ tin trong tuần. Tin không rõ ngày vẫn giữ, có đánh dấu."""
    items = []
    for entry in entries:
        title = clean_text(entry.get("title"), TITLE_MAX)
        url = normalize_url(entry.get("url") or "")
        if not title or not url:
            continue
        published = parse_date(entry.get("published"))
        if published is not None and not (start <= published < end):
            continue
        item = {
            "id": item_id(url, source["name"], title),
            "title": title,
            "summary": clean_text(entry.get("summary"), SUMMARY_MAX),
            "source_url": url,
            "published_date": published.astimezone(VN_TZ).isoformat(timespec="seconds") if published else None,
            "source": source["name"],
            "group": source["group"],
            "org": source["org"],
            "rank": source["rank"],
            "collected_at": now.isoformat(timespec="seconds"),
        }
        if published is None:
            item["date_unknown"] = True
        if entry.get("extra"):
            item["extra"] = entry["extra"]
        items.append(item)
    return items


def merge_items(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Gộp tin mới vào tin đã có theo id. Trả về (danh sách đã gộp, số tin mới thêm)."""
    by_id = {item["id"]: item for item in existing}
    added = 0
    for item in new:
        if item["id"] not in by_id:
            by_id[item["id"]] = item
            added += 1
    merged = sorted(by_id.values(), key=lambda i: i["published_date"] or "", reverse=True)
    return merged, added


# ---------- Chạy ----------

def run(week_id: str, sources: list[dict], out_dir: Path, workers: int = 8) -> int:
    now = datetime.now(VN_TZ)
    start, end = week_bounds(week_id)
    out_path = out_dir / f"week-{week_id}.json"

    existing: list[dict] = []
    if out_path.exists():
        existing = json.loads(out_path.read_text(encoding="utf-8")).get("items", [])

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(collect_source, sources))

    report = []
    merged = existing
    for source, (entries, error) in zip(sources, results):
        items = build_items(source, entries, start, end, now)
        merged, added = merge_items(merged, items)
        report.append({
            "source": source["name"],
            "status": "error" if error else "ok",
            "fetched": len(entries),
            "in_week": len(items),
            "new": added,
            "error": error,
        })

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "week": week_id,
        "window": {"from": start.isoformat(), "to": end.isoformat()},
        "updated_at": now.isoformat(timespec="seconds"),
        "sources": report,
        "items": merged,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Tuần {week_id}: {start:%d/%m} đến {end - timedelta(days=1):%d/%m/%Y}")
    print(f"{'Nguồn':<30} {'Tải về':>7} {'Trong tuần':>11} {'Mới':>5}  Trạng thái")
    for row in report:
        status = "OK" if row["status"] == "ok" else f"LỖI: {row['error']}"
        print(f"{row['source']:<30} {row['fetched']:>7} {row['in_week']:>11} {row['new']:>5}  {status}")
    failed = [r for r in report if r["status"] == "error"]
    print(f"\nTổng: {len(merged)} tin trong file, {sum(r['new'] for r in report)} tin mới lần chạy này, "
          f"{len(sources) - len(failed)}/{len(sources)} nguồn chạy được.")
    if failed:
        print("Nguồn lỗi: " + ", ".join(r["source"] for r in failed) + ". Tin đã lấy trước đó của các nguồn này vẫn được giữ.")
    print(f"File: {out_path}")
    return 2 if len(failed) == len(sources) else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Thu thập tin công nghệ trong tuần cho FPT Tech Pulse.")
    parser.add_argument("--week", help="Tuần cần lấy, dạng 2026-W52. Mặc định: tuần hiện tại.")
    parser.add_argument("--sources", type=Path, default=HERE / "sources.json", help="File danh sách nguồn.")
    parser.add_argument("--out", type=Path, default=HERE.parent / "data" / "raw", help="Thư mục lưu kết quả.")
    parser.add_argument("--only", help="Chỉ chạy các nguồn có tên chứa chuỗi này (để thử một nguồn).")
    args = parser.parse_args(argv)

    sources = json.loads(args.sources.read_text(encoding="utf-8"))
    if args.only:
        sources = [s for s in sources if args.only.lower() in s["name"].lower()]
        if not sources:
            print(f"Không có nguồn nào khớp với {args.only!r}.", file=sys.stderr)
            return 1
    week_id = args.week or week_id_of(datetime.now(VN_TZ))
    return run(week_id, sources, args.out)


if __name__ == "__main__":
    sys.exit(main())
