"""Agent Verify: Claude rút khẳng định và câu trích, code kiểm lại và gắn nhãn."""
from __future__ import annotations

import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import store  # noqa: E402
from llm import BudgetExceeded, LLMError, NoCredentials, ReplayMissing, as_data, load_prompt  # noqa: E402

LOG = logging.getLogger("tech_pulse")
STOP_THE_RUN = (BudgetExceeded, NoCredentials, ReplayMissing)


def _object(**properties) -> dict:
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


TEXT = {"type": "string"}
SCHEMA = _object(
    event=TEXT,
    claims={"type": "array", "items": _object(
        text=TEXT,
        kind={"type": "string", "enum": ["số liệu", "sự kiện", "phát ngôn", "dự báo"]},
        evidence={"type": "array", "items": _object(doc_id=TEXT, quote=TEXT, self_reported={"type": "boolean"},
                                                    citing={"type": ["string", "null"]})},
        conflicts={"type": "array", "items": _object(doc_id=TEXT, quote=TEXT, note=TEXT)},
    )},
    sponsored={"type": "boolean"},
    notes=TEXT,
)


def _readable(candidate: dict) -> list[dict]:
    """Bỏ bài tìm thêm mà code không mở được: khi đó mới chỉ có lời của model về bài ấy."""
    return [d for d in candidate["docs"] if d["found_by"] != "search" or d["fulltext_status"] == "ok"]


def _prompt(candidate: dict) -> str:
    articles = []
    for doc in _readable(candidate):
        body = doc["fulltext"] or "(không lấy được toàn văn, chỉ có tiêu đề và tóm tắt)"
        articles.append(f"Bài {doc['doc_id']}\n" + as_data("bai_bao", "\n".join([
            f"Nguồn: {doc['source']}", f"Ngày đăng: {doc.get('published_date') or 'không rõ'}", f"Link: {doc['url']}",
            f"Tiêu đề: {doc['title']}", f"Tóm tắt: {doc['summary']}", f"Toàn văn:\n{body}"])))
    return "\n\n".join(articles)


def _check(candidate: dict, llm, trusted: set[str]) -> dict:
    result = {key: candidate[key] for key in ("id", "item_ids", "field")}
    try:
        answer = llm.ask(f"verify-{candidate['id']}", load_prompt("verify"), _prompt(candidate), SCHEMA)
    except STOP_THE_RUN:
        raise
    except LLMError as exc:
        return {**result, "event": candidate["docs"][0]["title"], "claims": [], "sponsored": False, "notes": "",
                "confidence": "thap", "error": str(exc)}
    docs = {d["doc_id"]: d for d in _readable(candidate)}
    claims = [check.label_claim({**claim, "id": f"{candidate['id']}:c{n}"}, docs, trusted)
              for n, claim in enumerate(answer["claims"], 1)]
    return {**result, "event": answer["event"], "claims": claims, "sponsored": answer["sponsored"], "notes": answer["notes"],
            "confidence": check.candidate_confidence(claims, answer["sponsored"]), "error": None}


def run(week: str, llm, *, workers: int = 4) -> dict:
    evidence = store.load("evidence", week)
    candidates = evidence["candidates"]
    trusted = check.load_trusted()
    done, stopped = [], None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(_check, candidate, llm, trusted) for candidate in candidates]
        for number, job in enumerate(jobs, 1):
            if job.cancelled():
                continue
            try:
                done.append(job.result())
                LOG.info(f"[{number}/{len(jobs)}] {done[-1]['confidence']:<10} {done[-1]['event']}")
            except STOP_THE_RUN as exc:
                stopped = stopped or exc
                for waiting in jobs[number:]:
                    waiting.cancel()
    if stopped and not isinstance(stopped, BudgetExceeded):
        raise stopped
    result = {"week": week, "complete": stopped is None, "evidence_id": store.fingerprint(evidence), "candidates": done}
    store.save("verification", week, result)
    if stopped:
        raise stopped
    return result
