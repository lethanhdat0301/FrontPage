"""Bảng điểm của một tuần: chấm từng bước của quy trình từ các file đã lưu. Không gọi Claude, không tốn tiền.

    python agents/evaluate.py --week 2026-W52
    python agents/evaluate.py --week 2026-W52 --save data/review/truoc.json      # lưu điểm trước khi sửa prompt
    python agents/evaluate.py --week 2026-W52 --against data/review/truoc.json   # chạy lại xong thì so với điểm đã lưu

Mỗi dòng là một con số đếm được từ dữ liệu, kèm chiều nào là tốt. Bảng điểm không đọc được câu tiếng Việt
có đúng ý câu trích không: việc đó vẫn là của người duyệt.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_issue  # noqa: E402
import check  # noqa: E402
import collect  # noqa: E402
import store  # noqa: E402
import summarize  # noqa: E402

UP, DOWN, INFO = 1, -1, 0  # càng cao càng tốt, càng thấp càng tốt, chỉ để biết
# (mục, khoá, tên hiển thị, đơn vị, chiều tốt)
METRICS = [
    ("Chọn tin", "ung_vien", "Số ứng viên", "", INFO),
    ("Chọn tin", "linh_vuc_mong_nhat", "Số ứng viên của lĩnh vực ít nhất", "", UP),
    ("Chọn tin", "bien_tap_co_trong_ung_vien", "Tin của bản viết tay có trong ứng viên", "%", UP),
    ("Chọn tin", "chi_phi_chon_tin", "Chi phí", "USD", DOWN),
    ("Tìm thêm nguồn", "bai_tim_them", "Bài tìm thêm được giữ lại", "", INFO),
    ("Tìm thêm nguồn", "bai_tim_them_dung_duoc", "Bài giữ lại vừa mở được vừa ở trang trong danh sách", "%", UP),
    ("Tìm thêm nguồn", "bai_cong_bo_goc", "Trong đó là công bố gốc trên trang chính thức", "", INFO),
    ("Tìm thêm nguồn", "bai_ban_tin", "Trong đó là bản tin, blog cá nhân, cộng đồng", "", INFO),
    ("Tìm thêm nguồn", "bai_ngoai_danh_sach", "Bài Claude trả về ở trang ngoài danh sách", "", DOWN),
    ("Tìm thêm nguồn", "chi_phi_tim_nguon", "Chi phí", "USD", DOWN),
    ("Kiểm chứng", "khang_dinh", "Số khẳng định", "", INFO),
    ("Kiểm chứng", "khang_dinh_dung_duoc", "Khẳng định dùng được để viết", "%", UP),
    ("Kiểm chứng", "khang_dinh_xac_minh", "Khẳng định đã xác minh", "%", UP),
    ("Kiểm chứng", "khang_dinh_theo_cong_bo", "Khẳng định là lời của bên liên quan", "%", INFO),
    ("Kiểm chứng", "cau_trich_bi_loai", "Câu trích không khớp bài gốc", "%", DOWN),
    ("Kiểm chứng", "cau_trich_khong_duoc_tinh", "Câu trích lấy từ trang không được tính", "%", DOWN),
    ("Kiểm chứng", "bao_thieu_so", "Khẳng định bị báo thiếu số", "", DOWN),
    ("Kiểm chứng", "su_kien_tin_cay_cao", "Sự kiện có độ tin cậy cao", "", UP),
    ("Kiểm chứng", "su_kien_bi_loai", "Sự kiện bị loại", "", DOWN),
    ("Kiểm chứng", "chi_phi_kiem_chung", "Chi phí", "USD", DOWN),
    ("Tổng hợp", "so_tin", "Số tin trong bản nháp", "", INFO),
    ("Tổng hợp", "linh_vuc_nhieu_tin_nhat", "Số tin của lĩnh vực nhiều nhất", "", DOWN),
    ("Tổng hợp", "linh_vuc_khong_co_tin", "Lĩnh vực có sự kiện đủ tin cậy mà không có tin", "", DOWN),
    ("Tổng hợp", "su_kien_lon_bi_bo", "Sự kiện báo chí có độ tin cậy cao không được dùng", "", DOWN),
    ("Tổng hợp", "su_kien_nong_bi_bo", "Sự kiện nhiều nguồn hơn mà bị bỏ khỏi bản nháp", "", DOWN),
    ("Tổng hợp", "bien_tap_co_trong_ban_nhap", "Tin của bản viết tay có trong bản nháp", "%", UP),
    ("Tổng hợp", "tin_tin_cay_cao", "Tin có độ tin cậy cao", "", UP),
    ("Tổng hợp", "truong_qua_dai", "Trường dài quá mức", "", DOWN),
    ("Tổng hợp", "tin_khong_co_con_so", "Tin không có con số", "", INFO),
    ("Tổng hợp", "chi_phi_tong_hop", "Chi phí", "USD", DOWN),
    ("Cả lần chạy", "chi_phi_tong", "Tổng chi phí", "USD", DOWN),
]
STEPS = {"triage": "chon_tin", "search": "tim_nguon", "verify": "kiem_chung", "summarize": "tong_hop"}


def _percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _optional(kind: str, week: str) -> dict | None:
    try:
        return store.load(kind, week) if store.path(kind, week).exists() else None
    except ValueError:  # bản nháp đang sửa dở
        return None


def _covered(editorial: dict | None, items: set[str]) -> float | None:
    """Phần trăm số tin của bản viết tay có ít nhất một bài gốc nằm trong `items`."""
    stories = (editorial or {}).get("stories") or []
    return _percent(sum(bool(set(s.get("items", [])) & items) for s in stories), len(stories))


def _costs(week: str, candidate_ids: set[str]) -> dict[str, float]:
    """Chi phí từng bước theo câu trả lời mới nhất đã lưu của mỗi lời gọi. Câu trả lời cũ của prompt cũ không được tính."""
    latest: dict[str, tuple[float, float]] = {}
    for file in (store.ROOT / "data" / "llm-cache").glob("*.json"):
        name = file.stem.rpartition("-")[0]
        step, _, rest = name.partition("-")
        try:
            record = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if step in ("search", "verify"):
            mine = rest in candidate_ids
        else:
            mine = str((record.get("request") or {}).get("user", "")).startswith(f"Tuần {week}.")
        if mine and step in STEPS:
            latest[name] = max(latest.get(name, (0.0, 0.0)), (file.stat().st_mtime, record.get("cost_usd") or 0.0))
    spent = Counter()
    for name, (_, cost) in latest.items():
        spent[STEPS[name.partition("-")[0]]] += cost
    out = {f"chi_phi_{step}": round(spent[step], 2) for step in STEPS.values()}
    return {**out, "chi_phi_tong": round(sum(spent.values()), 2)}


def score(week: str) -> dict:
    """Điểm của một tuần. Mục nào chưa có dữ liệu thì là None."""
    evidence, verification = store.load("evidence", week), store.load("verification", week)
    draft, editorial = _optional("draft", week), _optional("editorial", week)
    fields = store.fields(week)
    trusted = check.load_trusted()
    candidates = evidence["candidates"]
    by_id = {c["id"]: c for c in candidates}

    found = [d for c in candidates for d in c["docs"] if d["found_by"] == "search"]
    outside = [d for d in found if not check._counts(d, trusted)]
    scores = {
        "ung_vien": len(candidates),
        "linh_vuc_mong_nhat": min((sum(c["field"] == n for c in candidates) for n in range(len(fields))), default=0),
        "bien_tap_co_trong_ung_vien": _covered(editorial, {i for c in candidates for i in c["item_ids"]}),
        "bai_tim_them": len(found),
        "bai_tim_them_dung_duoc": _percent(sum(d["fulltext_status"] == "ok" and d not in outside for d in found), len(found)),
        "bai_cong_bo_goc": sum(d["rank"] == "D" for d in found),
        "bai_ban_tin": sum(d["rank"] == "E" for d in found),
        "bai_ngoai_danh_sach": len(outside) + sum(c.get("search", {}).get("outside_trusted", 0) for c in candidates),
    }

    checked = verification["candidates"]
    claims = [(c["id"], claim) for c in checked for claim in c["claims"]]
    labels = Counter(claim["label"] for _, claim in claims)
    doc_of = {(c["id"], d["doc_id"]): d for c in candidates for d in c["docs"]}
    kept = [doc_of[cid, e["doc_id"]] for cid, claim in claims for e in claim["evidence"] if (cid, e["doc_id"]) in doc_of]
    dropped = sum("note" not in e for _, claim in claims for e in claim["rejected_quotes"])
    uncounted = sum(not check._counts(doc, trusted) for doc in kept)
    scores |= {
        "khang_dinh": len(claims),
        "khang_dinh_dung_duoc": _percent(sum(labels[name] for name in summarize.USABLE_LABELS), len(claims)),
        "khang_dinh_xac_minh": _percent(labels["xac_minh"], len(claims)),
        "khang_dinh_theo_cong_bo": _percent(labels["theo_cong_bo"], len(claims)),
        "cau_trich_bi_loai": _percent(dropped, len(kept) + dropped),
        "cau_trich_khong_duoc_tinh": _percent(uncounted, len(kept)),
        "bao_thieu_so": sum(bool(claim["missing_numbers"] and claim["evidence"]) for _, claim in claims),
        "su_kien_tin_cay_cao": sum(c["confidence"] == "cao" for c in checked),
        "su_kien_bi_loai": sum(c["confidence"] == "thap" for c in checked),
    }

    stories = (draft or {}).get("stories")
    drafted = dict.fromkeys(["so_tin", "linh_vuc_nhieu_tin_nhat", "linh_vuc_khong_co_tin", "su_kien_lon_bi_bo",
                             "su_kien_nong_bi_bo",
                             "bien_tap_co_trong_ban_nhap", "tin_tin_cay_cao", "truong_qua_dai", "tin_khong_co_con_so"])
    if stories:
        used = {i.rpartition(":")[0] for s in stories for i in (s.get("verification") or {}).get("claims_used", [])}
        per_field = Counter(s["field"] for s in stories)
        open_fields = {by_id[c["id"]]["field"] for c in checked if c["confidence"] != "thap" and c["id"] in by_id}
        # Bản nháp phải lấy tin theo số nguồn đưa tin. Đếm các sự kiện dùng được mà bị bỏ, trong khi sự kiện ít nguồn hơn lại được dùng.
        news = {it["id"]: it for it in store.load("raw", week)["items"]}
        heat = {c["id"]: build_issue.source_count([news[i] for i in c["item_ids"] if i in news]) for c in candidates}
        coolest = min((heat[i] for i in used if i in heat), default=None)
        drafted = {
            "so_tin": len(stories),
            "linh_vuc_nhieu_tin_nhat": max(per_field.values()),
            "linh_vuc_khong_co_tin": len(open_fields - set(per_field) - {None}),
            "su_kien_lon_bi_bo": sum(c["confidence"] == "cao" and c["id"] not in used and by_id.get(c["id"], {}).get("kind") == "news"
                                     for c in checked),
            "su_kien_nong_bi_bo": None if coolest is None else sum(
                c["confidence"] != "thap" and c["id"] not in used and heat.get(c["id"], 0) > coolest for c in checked),
            "bien_tap_co_trong_ban_nhap": _covered(editorial, {i for s in stories for i in s.get("items", [])}),
            "tin_tin_cay_cao": sum((s.get("verification") or {}).get("confidence") == "cao" for s in stories),
            "truong_qua_dai": sum(len(str(s.get(name, "")).strip()) > limit for s in stories for name, limit in summarize.LIMITS.items()),
            "tin_khong_co_con_so": sum("number" not in s for s in stories),
        }
    return {**scores, **drafted, **_costs(week, set(by_id))}


def _show(value, unit: str) -> str:
    if value is None:
        return "-"
    if unit == "%":
        return f"{value:.1f}%".replace(".", ",")
    if unit == "USD":
        return f"{value:.2f} USD".replace(".", ",")
    return str(value)


def _change(now, before, unit: str, direction: int) -> str:
    if now is None or before is None:
        return ""
    delta = now - before
    if not delta:
        return "0"
    shown = f"{delta:+.2f}" if unit == "USD" else f"{delta:+.1f}" if unit == "%" else f"{delta:+d}"
    verdict = "" if direction == INFO else "tốt hơn" if delta * direction > 0 else "xấu hơn"
    return f"{shown.replace('.', ',')}  {verdict}".rstrip()


def render(week: str, scores: dict, before: dict | None = None) -> str:
    """Bảng chữ, mỗi mục một bước. Có `before` thì thêm cột trước, sau và mức đổi."""
    lines = [f"Bảng điểm tuần {week} (đọc từ file đã lưu, không gọi Claude)"]
    section = None
    for group, key, label, unit, direction in METRICS:
        now, old = scores.get(key), (before or {}).get(key)
        if now is None and old is None:
            continue
        if group != section:
            section = group
            lines += ["", group + ("" if before is None else f"{'':<{52 - len(group)}}{'Trước':>12}{'Sau':>12}  Đổi")]
        if before is None:
            lines.append(f"  {label:<50}{_show(now, unit):>12}")
        else:
            lines.append(f"  {label:<50}{_show(old, unit):>12}{_show(now, unit):>12}  {_change(now, old, unit, direction)}".rstrip())
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chấm điểm một tuần từ các file đã lưu, không gọi Claude.")
    parser.add_argument("--week", help="Tuần cần chấm, dạng 2026-W52. Mặc định là tuần hiện tại.")
    parser.add_argument("--save", metavar="FILE", help="Lưu điểm ra file JSON để so sau này.")
    parser.add_argument("--against", metavar="FILE", help="So với điểm đã lưu bằng --save.")
    args = parser.parse_args(argv)
    week = args.week or collect.week_id_of(datetime.now(collect.VN_TZ))
    try:
        scores = score(week)
        before = json.loads(Path(args.against).read_text(encoding="utf-8"))["scores"] if args.against else None
    except (store.MissingFile, OSError, ValueError, KeyError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(render(week, scores, before), end="")
    if args.save:
        store.write_text(Path(args.save), json.dumps({"week": week, "scores": scores}, ensure_ascii=False, indent=2) + "\n")
        print(f"\nĐã lưu điểm vào {args.save}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
