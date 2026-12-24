"""Đường dẫn và đọc/ghi các file dữ liệu theo tuần."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {
    "raw": "raw/week-{}.json", "evidence": "evidence/week-{}.json", "verification": "verification/week-{}.json",
    "draft": "editorial/week-{}.draft.json", "editorial": "editorial/week-{}.json", "review": "review/week-{}.md",
    "recording": "recording/week-{}.json",  # bằng chứng của lần chạy trọn gần nhất, để --replay
}
MADE_BY = {"raw": "python collector/collect.py --week {}", "evidence": "python agents/run_week.py crawl --week {}",
           "verification": "python agents/run_week.py verify --week {}",
           "recording": "python agents/run_week.py all --week {}"}

# Dùng khi chưa có bản tin tuần trước để theo.
FIELDS = ["AI và tác nhân", "An ninh mạng", "Lượng tử", "Chip và hạ tầng", "Robot và không gian", "Việt Nam"]
PRIORITIES = ["Hành động ngay", "Theo dõi sát", "Quan sát"]


class MissingFile(RuntimeError):
    """Thiếu file của bước trước."""


def path(kind: str, week: str) -> Path:
    return ROOT / "data" / FILES[kind].format(week)


def load(kind: str, week: str) -> dict:
    target = path(kind, week)
    if not target.exists():
        hint = f" Chạy trước: {MADE_BY[kind].format(week)}" if kind in MADE_BY else ""
        raise MissingFile(f"Chưa có file {target}.{hint}")
    return json.loads(target.read_text(encoding="utf-8"))


def write_text(target: Path, text: str) -> Path:
    """Ghi qua file tạm để không bao giờ để lại file dở dang."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(target)
    return target


def save(kind: str, week: str, data: dict) -> Path:
    return write_text(path(kind, week), json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def fingerprint(evidence: dict) -> str:
    """Dấu vết của bằng chứng, để biết kết quả kiểm chứng có đúng là của nó không."""
    return hashlib.sha256(json.dumps(evidence["candidates"], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def previous_editorial(week: str) -> dict | None:
    """Bản biên tập chính thức mới nhất của các tuần trước. Không lấy bản cùng tuần và bản nháp."""
    weeks = []
    for file in (ROOT / "data" / "editorial").glob("week-*.json"):
        match = re.fullmatch(r"week-(\d{4}-W\d{2})\.json", file.name)
        if match and match[1] < week:
            weeks.append(match[1])
    return load("editorial", max(weeks)) if weeks else None


def fields_and_priorities(week: str) -> tuple[list[str], list[str]]:
    previous = previous_editorial(week) or {}
    return previous.get("fields") or FIELDS, previous.get("priorities") or PRIORITIES
