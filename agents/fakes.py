"""Đồ giả dùng chung cho test: LLM trả lời sẵn và vài tin mẫu."""
from __future__ import annotations

import copy


class FakeLLM:
    """`answers` nối tên bước (hoặc phần đầu của tên) với câu trả lời, danh sách câu trả lời lần lượt, hoặc một lỗi."""

    def __init__(self, answers: dict):
        self.answers = {k: list(v) if isinstance(v, list) else v for k, v in answers.items()}
        self.asked: list[dict] = []
        self.spent, self.calls, self.cached_calls = 0.0, 0, 0

    def ask(self, name, system, user, schema, **options):
        self.asked.append({"name": name, "system": system, "user": user, "schema": schema, **options})
        key = max((k for k in self.answers if name == k or name.startswith(k + "-")), key=len, default=None)
        if key is None:
            raise AssertionError(f"Test chưa chuẩn bị câu trả lời cho bước {name}")
        answer = self.answers[key]
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)

    def names(self) -> list[str]:
        return [a["name"] for a in self.asked]


def item(item_id, source="Báo A", org=None, rank="B", title=None, summary="", url=None, **extra):
    return {"id": item_id, "title": title or f"Tiêu đề của tin {item_id}", "summary": summary,
            "source_url": url or f"https://{item_id}.example.com/bai", "published_date": "2026-12-22T09:00:00+07:00",
            "source": source, "group": "Quốc tế", "org": source if org is None else org, "rank": rank,
            "collected_at": "2026-12-24T08:00:00+07:00", **({"extra": extra} if extra else {})}


def raw(*items, week="2026-W52"):
    return {"week": week, "updated_at": "2026-12-24T21:44:24+07:00", "sources": [], "items": list(items)}
