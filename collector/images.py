"""Lấy ảnh đại diện của bài gốc cho từng tin trong bản biên tập.

  python collector/images.py --week 2026-W52   Ghi data/images/week-<tuần>.json

Chạy sau khi đã có bản biên tập và trước bước `build_issue.py build`. Với mỗi tin, script mở lần lượt
các bài gốc và lấy ảnh mà trang báo khai trong thẻ og:image (ảnh hiện ra khi chia sẻ link).

Chỉ lưu đường dẫn ảnh và tên nguồn. Ảnh thuộc về tòa soạn nên không tải về và không đưa vào repo;
trang web tải ảnh thẳng từ báo và ghi nguồn ảnh.

Chỉ dùng thư viện chuẩn của Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_issue  # noqa: E402
import collect  # noqa: E402

ROOT = build_issue.ROOT
sys.path.insert(0, str(ROOT / "agents"))
import fetch  # noqa: E402  - bộ tải trang bài báo của các agent: chỉ mở địa chỉ công khai, giới hạn dung lượng

TRIES = 4              # số bài gốc tối đa mở cho một tin
MIN_WIDTH = 300        # ảnh khai bề rộng nhỏ hơn mức này thường là logo
IMAGE_KEYS = ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src")
# Ảnh chung của cả trang báo chứ không phải ảnh của bài. Chỉ khớp nguyên từ trong tên file:
# "site-logo.png" bị bỏ, còn "analogous-chip.jpg" hay "maxresdefault.jpg" vẫn là ảnh bài.
NOT_A_PHOTO = re.compile(r"(?:^|[-_.])(?:logo|favicon|placeholder|default|no[-_]?image|blank|sprite)(?:[-_.]|$)", re.IGNORECASE)
NOT_A_PHOTO_TYPE = (".svg", ".ico", ".gif")


# ---------- Đọc thẻ ảnh ----------

class _HeadMeta(HTMLParser):
    """Gom các thẻ <meta> trong <head>. Thẻ meta trong thân bài có thể là của quảng cáo nên bỏ qua."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.done = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "body":
            self.done = True
        if tag != "meta" or self.done:
            return
        fields = {k.lower(): (v or "").strip() for k, v in attrs}
        key = (fields.get("property") or fields.get("name") or "").lower()
        if key and fields.get("content"):
            self.meta.setdefault(key, fields["content"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "head":
            self.done = True


def find_image(html: str, page_url: str) -> str | None:
    """Đường dẫn https của ảnh đại diện bài viết, hoặc None nếu trang không khai ảnh dùng được."""
    parser = _HeadMeta()
    try:
        parser.feed(html)
    except Exception:  # HTML hỏng: coi như không có ảnh
        return None
    meta = parser.meta
    width = meta.get("og:image:width", "")
    og_too_small = width.isdigit() and int(width) < MIN_WIDTH
    for key in IMAGE_KEYS:  # ảnh og không dùng được thì thử ảnh twitter của cùng trang
        if og_too_small and key.startswith("og:"):
            continue
        url = _photo_url(meta.get(key, ""), page_url)
        if url:
            return url
    return None


def _photo_url(raw: str, page_url: str) -> str | None:
    """Đổi giá trị của một thẻ ảnh thành đường dẫn https, hoặc None nếu đó không phải ảnh bài dùng được."""
    if not raw:
        return None
    try:
        url = urljoin(page_url, raw)
        parts = urlsplit(url)
        port = parts.port
    except ValueError:  # địa chỉ viết sai
        return None
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    if parts.scheme == "http" and port is not None:
        return None  # trang web chỉ tải ảnh https, mà cổng http ghi rõ thì không đổi sang https được
    path = parts.path.lower()
    if path.endswith(NOT_A_PHOTO_TYPE) or NOT_A_PHOTO.search(path.rsplit("/", 1)[-1]):
        return None
    return "https://" + url.split("://", 1)[1]


# ---------- Chọn ảnh cho từng tin ----------

def _host_in(url: str, sites: list[str]) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == site or host.endswith("." + site) for site in sites)


def collect_images(issue: dict, download=fetch.download, is_public=fetch.is_public_url,
                   unreadable: list[str] | None = None, tries: int = TRIES) -> dict[str, dict]:
    """Với mỗi tin, lấy ảnh của bài gốc đầu tiên có ảnh. Trả về {mã tin: {url, source, page}}.

    Bài gốc theo đúng thứ tự trên trang (nguồn uy tín trước). Ảnh đã dùng cho tin trước thì bỏ qua,
    vì hai tin khác nhau mà chung một ảnh thường là ảnh chung của tờ báo.
    """
    found: dict[str, dict] = {}
    used: set[str] = set()
    for story in issue["stories"]:
        opened = 0
        for link in story.get("links") or []:
            page = link.get("url") or ""
            if opened >= tries:
                break
            try:
                if urlsplit(page).scheme not in ("http", "https") or _host_in(page, unreadable or []) or not is_public(page):
                    continue
                opened += 1
                image = find_image(download(page), page)
            except Exception:  # noqa: BLE001 - một link hỏng hay một trang lỗi không được làm dừng cả lượt lấy ảnh
                continue
            if image and image not in used:
                used.add(image)
                found[str(story["id"])] = {"url": image, "source": link["source"], "page": page}
                break
    return found


# ---------- Dòng lệnh ----------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lấy ảnh đại diện của bài gốc cho từng tin trong bản biên tập.")
    parser.add_argument("--week", help="Tuần cần lấy ảnh, dạng 2026-W52. Mặc định là tuần hiện tại.")
    args = parser.parse_args(argv)
    week_id = args.week or collect.week_id_of(datetime.now(collect.VN_TZ))
    try:
        collect.week_bounds(week_id)
        raw = build_issue.load_json(build_issue.raw_path(week_id), "file tin đã thu thập")
        issue = build_issue.build_issue(raw, build_issue.load_json(build_issue.editorial_path(week_id), "bản biên tập"))
    except (build_issue.IssueError, ValueError) as err:
        print(err, file=sys.stderr)
        return 1
    unreadable_file = ROOT / "agents" / "unreadable_sites.json"
    unreadable = json.loads(unreadable_file.read_text(encoding="utf-8")) if unreadable_file.exists() else []
    found = collect_images(issue, unreadable=unreadable)
    out = build_issue.images_path(week_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    result = {"week": week_id, "updated_at": datetime.now(collect.VN_TZ).isoformat(timespec="seconds"),
              "note": "Chỉ là đường dẫn tới ảnh trên trang báo. Ảnh thuộc về nguồn ghi trong source.",
              "images": found}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    missing = [str(s["id"]) for s in issue["stories"] if str(s["id"]) not in found]
    print(f"{len(found)}/{len(issue['stories'])} tin có ảnh. File: {out}")
    if missing:
        print("Tin chưa có ảnh (id): " + ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
