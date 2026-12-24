"""Làm bản nháp bản tin tuần bằng ba agent: crawl, verify, summarize.

    python agents/run_week.py all --week 2026-W52
    python agents/run_week.py relabel --week 2026-W52    # sau khi sửa code kiểm tra: gắn nhãn lại, không gọi Claude

Chỉ ghi bản nháp và báo cáo. Không bao giờ ghi vào bản biên tập chính thức hay trang web.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402
import crawl  # noqa: E402
import review  # noqa: E402
import store  # noqa: E402
import summarize  # noqa: E402
import verify  # noqa: E402
from fetch import fetch_fulltext  # noqa: E402
from llm import LLM, BudgetExceeded, LLMError, NoCredentials  # noqa: E402

LOG = logging.getLogger("tech_pulse")
NO_KEY = 'Chưa đăng nhập Claude API. Chạy "ant auth login" hoặc đặt biến ANTHROPIC_API_KEY rồi chạy lại.'


def write_draft(week: str, draft: dict) -> Path:
    """Ghi bản nháp. Bản cũ có nội dung khác thì được giữ lại dưới tên khác, vì có thể đã có người sửa."""
    path = store.path("draft", week)
    if path.exists():
        try:
            same = store.load("draft", week) == draft
        except ValueError:  # đang sửa dở nên chưa đúng JSON, càng phải giữ
            same = False
        if same:
            return path
        stamp = f"{datetime.now(collect.VN_TZ):%Y%m%d-%H%M%S}"
        backup = path.with_name(f"week-{week}.draft.{stamp}.json")
        number = 2
        while backup.exists():
            backup = path.with_name(f"week-{week}.draft.{stamp}-{number}.json")
            number += 1
        path.rename(backup)
        LOG.info(f"Bản nháp cũ được giữ ở {backup}")
    return store.save("draft", week, draft)


def _summarize(week: str, llm: LLM) -> bool:
    result = summarize.run(week, llm)
    if not llm.replay and (result["draft"] or not store.path("recording", week).exists()):
        store.save("recording", week, store.load("evidence", week))  # lần chạy hỏng không đè bản ghi tốt
    report = store.write_text(store.path("review", week),
                              review.render(week, result, store.load("verification", week), store.load("evidence", week), llm))
    if result["draft"]:
        LOG.info(f"Bản nháp {len(result['draft']['stories'])} tin: {write_draft(week, result['draft'])}")
    else:
        print("Không tạo được bản nháp hợp lệ. Lý do nằm trong báo cáo duyệt.", file=sys.stderr)
    LOG.info(f"Báo cáo duyệt: {report}")
    return result["draft"] is not None


def _run(args: argparse.Namespace, week: str, client) -> int:
    collect.week_bounds(week)  # tuần viết sai thì báo ngay
    if args.command == "relabel":
        _, changed = verify.relabel(week)
        LOG.info(f"Đã gắn nhãn lại bằng code hiện tại, không hỏi Claude: {changed} khẳng định đổi nhãn.\n"
                 f"Viết lại bản nháp theo nhãn mới: python agents/run_week.py summarize --week {week}")
        return 0
    llm = LLM(store.ROOT / "data" / "llm-cache", budget_usd=args.budget_usd, replay=args.replay, force=args.force, client=client)
    ok = True
    try:
        if args.command in ("crawl", "all"):
            crawl.run(week, llm, limit=args.limit, add=args.add, replay=args.replay, force=args.force, fetcher=fetch_fulltext)
        if args.command in ("verify", "all"):
            verify.run(week, llm)
        if args.command in ("summarize", "all"):
            ok = _summarize(week, llm)
    finally:
        LOG.info(f"{llm.calls} lời gọi Claude, dùng lại {llm.cached_calls} câu trả lời đã lưu, chi phí ước tính {llm.spent:.2f} USD.")
    return 0 if ok else 1


def main(argv: list[str] | None = None, client=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Làm bản nháp FPT Tech Pulse từ tin đã thu thập.")
    parser.add_argument("command", choices=["crawl", "verify", "summarize", "all", "relabel"],
                        help="relabel: gắn nhãn lại kết quả kiểm chứng đã lưu sau khi sửa code kiểm tra, không gọi Claude.")
    parser.add_argument("--week", help="Tuần cần làm, dạng 2026-W52. Mặc định là tuần hiện tại.")
    parser.add_argument("--limit", type=int, default=50, help="Số ứng viên tối đa do máy chọn, chưa kể paper, lỗ hổng và tin thêm tay. "
                             "Khi nhỏ hơn số sự kiện được chọn, máy giữ các sự kiện quan trọng nhất, chia đều cho các lĩnh vực.")
    parser.add_argument("--add", action="extend", nargs="+", default=[], metavar="MÃ_TIN", help="Thêm tay tin trong data/raw vào danh sách ứng viên.")
    parser.add_argument("--budget-usd", type=float, default=20.0, help="Dừng khi chi phí ước tính chạm mức này. Mặc định 20.")
    parser.add_argument("--replay", action="store_true", help="Phát lại lần chạy trọn gần nhất từ bản lưu, không cần mạng hay key. Bỏ qua --limit và --add.")
    parser.add_argument("--force", action="store_true", help="Hỏi Claude và tải trang lại từ đầu, không dùng bản lưu.")
    args = parser.parse_args(argv)
    if args.replay and args.force:
        parser.error("--replay và --force không dùng cùng nhau.")
    week = args.week or collect.week_id_of(datetime.now(collect.VN_TZ))

    handler = logging.StreamHandler(sys.stdout)
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    LOG.propagate = False
    try:
        return _run(args, week, client)
    except NoCredentials as exc:
        print(f"{NO_KEY}\n({exc})", file=sys.stderr)
        return 2
    except BudgetExceeded as exc:
        print(f"{exc} Phần đã xong được lưu lại. Chạy lại với --budget-usd lớn hơn để làm tiếp.", file=sys.stderr)
        return 3
    except (LLMError, store.MissingFile, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        LOG.removeHandler(handler)


if __name__ == "__main__":
    sys.exit(main())
