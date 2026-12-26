"""Máy chủ của FPT Tech Pulse kèm phần tạo video. Chỉ nghe trên máy này (127.0.0.1).

  video\\run.bat   hoặc   bash video/run.sh      rồi mở http://localhost:5173/video/

Phục vụ thư mục web/ như `python -m http.server`, thêm các địa chỉ /api/video/... cho trang tạo video.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image

import jobs
import kich_ban

ROOT = Path(__file__).resolve().parent
MAX_JSON, MAX_PHOTO = 1_000_000, 25_000_000
PHOTO_TYPES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
STEPS = {"mc": ("giong", "xem", "video"), "heygen": ("giong", "thu", "video")}
VOICES = [  # tên, giới tính, miền, kiểu đọc (python video/heygen/main.py --voices)
    ("Mai Anh", "nữ", "Bắc", "tin tức"), ("Thùy Dung", "nữ", "Nam", "tin tức"),
    ("Minh Đức", "nam", "Bắc", "tin tức"), ("Minh Triết", "nam", "Nam", "tin tức"),
    ("Trúc Ly", "nữ", "Bắc", "tự nhiên"), ("Ngọc Huyền", "nữ", "Bắc", "tự nhiên"),
    ("Đoan Trang", "nữ", "Bắc", "tự nhiên"), ("Ngọc Trân", "nữ", "Trung", "tự nhiên"),
    ("Ngọc Linh", "nữ", "Bắc", "kể chuyện"), ("Thục Đoan", "nữ", "Nam", "kể chuyện"),
    ("Quỳnh Anh", "nữ", "Bắc", "đọc truyện"), ("Mỹ Duyên", "nữ", "Nam", "đọc truyện"),
    ("Kim Thanh", "nữ", "Nam", "đọc truyện"), ("Hải Đăng", "nam", "Bắc", "tự nhiên"),
    ("Phạm Tuyên", "nam", "Bắc", "tự nhiên"), ("Xuân Vĩnh", "nam", "Bắc", "tự nhiên"),
    ("Quốc Tuấn", "nam", "Bắc", "tự nhiên"), ("Adam bựa", "nam", "Bắc", "tự nhiên"),
    ("Quang Sơn", "nam", "Trung", "tự nhiên"), ("Adam", "nam", "Nam", "tự nhiên"),
    ("Thiện Minh", "nam", "Bắc", "kể chuyện"), ("Thanh Bình", "nam", "Bắc", "kể chuyện"),
    ("Thiền Tâm Đức", "nam", "Bắc", "kể chuyện"), ("Thái Sơn", "nam", "Nam", "kể chuyện"),
    ("Đức Trí", "nam", "Nam", "đọc truyện")]
current, start_lock = None, threading.Lock()


class BadRequest(ValueError):
    pass


def env_file(name):
    path, values = ROOT / name, {}
    for line in path.read_text("utf-8-sig").splitlines() if path.is_file() else ():
        key, equals, value = line.partition("=")
        if equals and not line.lstrip().startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    return values


def has_key(name):
    return bool(os.environ.get(name) or env_file(".env").get(name))


def photos():
    if not jobs.INPUT.is_dir():
        return []
    found = [p for p in jobs.INPUT.iterdir() if p.suffix in PHOTO_TYPES.values()]
    return [p.name for p in sorted(found, key=lambda p: -p.stat().st_mtime)]


def missing_tools():
    """Thứ còn thiếu để dựng video MC hoạt hình."""
    missing = []
    if not shutil.which("node"):
        missing.append("Node.js")
    elif not (ROOT / "node_modules" / "playwright-core").is_dir():
        missing.append("playwright-core (chạy lại video\\run.bat để cài)")
    return missing


def state():
    return {"week": kich_ban.load_issue(jobs.ISSUE)["issue"]["week"],
            "voices": [dict(zip(("name", "gender", "region", "style"), v)) for v in VOICES],
            "words": json.loads((ROOT / "phat-am.json").read_text("utf-8")),
            "missing": missing_tools(), "keys": {"heygen": has_key("HEYGEN_API_KEY"),
                                                 "elevenlabs": has_key("ELEVENLABS_API_KEY")},
            "prompt": env_file("config.env").get("PROMPT", ""), "photos": photos(),
            "job": current.view() if current else None, "videos": jobs.finished()}


# --- Kiểm tra yêu cầu từ trang ------------------------------------------------
def choice(data, name, allowed):
    if data.get(name) not in allowed:
        raise BadRequest(f"Giá trị của {name} không hợp lệ.")
    return data[name]


def number(data, name, low, high):
    value = data.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise BadRequest(f"{name} phải là số từ {low} đến {high}.")
    return value


def text(data, name, limit):
    value = data.get(name)
    if not isinstance(value, str) or len(value) > limit:
        raise BadRequest(f"{name} phải là chữ, tối đa {limit} ký tự.")
    return " ".join(value.split())


def read_words(data):
    words = data.get("words")
    if not isinstance(words, dict) or len(words) > 300:
        raise BadRequest("Bảng cách đọc không hợp lệ.")
    for shown, spoken in words.items():
        if not isinstance(spoken, str) or not shown.strip() or not spoken.strip() \
                or len(shown) + len(spoken) > 200 or re.search(r"[{}|\n]", shown + spoken):
            raise BadRequest(f"Cách đọc của '{shown}' không hợp lệ.")
    return {shown.strip(): " ".join(spoken.split()) for shown, spoken in words.items()}


def read_parts(data, page):
    known, parts, used = {s["id"] for s in page["stories"]}, [], set()
    for part in data.get("parts") if isinstance(data.get("parts"), list) else []:
        story = part.get("id") if isinstance(part, dict) else -1
        lines = part.get("lines") if isinstance(part, dict) else None
        if not isinstance(lines, list) or not all(isinstance(x, str) and len(x) <= 1000 for x in lines):
            raise BadRequest("Lời đọc không hợp lệ; mỗi câu tối đa 1000 ký tự.")
        if story is not None and (story not in known or story in used):
            raise BadRequest("Bản tin vừa được dựng lại. Tải lại trang rồi chọn tin lại.")
        used.add(story if story is not None else object())
        lines = [" ".join(line.split()) for line in lines if re.search(r"\w", line)]
        for line in lines:
            kich_ban.check_braces(line)
        if lines:
            parts.append({"id": story, "lines": lines})
    if not any(p["id"] is not None for p in parts):
        raise BadRequest("Chọn ít nhất một tin có lời đọc.")
    return parts


def make_job(data):
    engine = choice(data, "engine", tuple(STEPS))
    step = choice(data, "step", STEPS[engine])
    page = kich_ban.load_issue(jobs.ISSUE)
    if data.get("week") != page["issue"]["week"]:
        raise BadRequest("Đã có số bản tin mới. Tải lại trang rồi chọn tin lại.")
    parts, given = read_parts(data, page), data.get("settings")
    if not isinstance(given, dict):
        raise BadRequest("Thiếu thiết lập.")
    settings = {"title": text(given, "title", 90), "words": read_words(given)}
    if engine == "mc":
        if step != "giong" and missing_tools():
            raise BadRequest("Máy còn thiếu: " + ", ".join(missing_tools()) + ".")
        settings |= {"voice": choice(given, "voice", [v[0] for v in VOICES if v[1] == "nữ"]),
                     "pitch": number(given, "pitch", 0.9, 1.2), "music": number(given, "music", 0, 2),
                     "shirt": choice(given, "shirt", ("xanh", "do", "xanh-la", "tim", "trang", "den")),
                     "hair": choice(given, "hair", ("nau", "den", "hat-de")),
                     "captions": choice(given, "captions", (True, False)),
                     "images": choice(given, "images", (True, False)),
                     "listen": choice(given, "listen", (True, False))}
        return jobs.presenter_job(page, parts, settings, step, bool(data.get("renew")))
    settings |= {"voice": choice(given, "voice", [v[0] for v in VOICES]),
                 "tts": choice(given, "tts", ("vieneu", "elevenlabs")),
                 "model": choice(given, "model", ("heygen-avatar-6", "heygen-avatar-6-turbo")),
                 "resolution": choice(given, "resolution", ("1080p", "2k")),
                 "prompt": text(given, "prompt", 1200), "max_cost": number(given, "max_cost", 0.5, 200)}
    if not settings["prompt"]:
        raise BadRequest("Mô tả cử chỉ đang trống.")
    if settings["tts"] == "elevenlabs" and not has_key("ELEVENLABS_API_KEY"):
        raise BadRequest("Chưa có ELEVENLABS_API_KEY trong video/.env.")
    settings["photo"] = given.get("photo") if given.get("photo") in photos() else ""
    if step != "giong":
        if not has_key("HEYGEN_API_KEY"):
            raise BadRequest("Chưa có HEYGEN_API_KEY trong video/.env.")
        if not settings["photo"]:
            raise BadRequest("Chọn một ảnh chân dung.")
        if data.get("agreed") is not True:
            raise BadRequest("Cần xác nhận người trong ảnh đã đồng ý và bạn chấp nhận chi phí HeyGen.")
    return jobs.portrait_job(page, parts, settings, step)


def start(data):
    global current
    with start_lock:
        if current and current.thread.is_alive():
            raise BadRequest("Đang có một việc chạy. Chờ xong hoặc bấm Dừng.")
        current = make_job(data)
        current.thread.start()
    return current.view()


def save_photo(data):
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (OSError, Image.DecompressionBombError) as error:
        raise BadRequest("Không đọc được ảnh này.") from error
    if image.format not in PHOTO_TYPES:
        raise BadRequest("Chỉ nhận ảnh JPG, PNG hoặc WEBP.")
    if min(image.size) < 480:
        raise BadRequest(f"Ảnh quá nhỏ ({image.width}x{image.height}), cạnh ngắn cần từ 480 điểm ảnh.")
    jobs.INPUT.mkdir(exist_ok=True)
    name = hashlib.sha256(data).hexdigest()[:12] + PHOTO_TYPES[image.format]
    (jobs.INPUT / name).write_bytes(data)
    return {"name": name, "photos": photos()}


# --- HTTP ---------------------------------------------------------------------
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT.parent / "web"), **kwargs)

    def log_message(self, form, *args):
        if not str(args[1] if len(args) > 1 else "").startswith(("2", "3")):
            super().log_message(form, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def local(self):
        """Chỉ nhận yêu cầu tới localhost, và không nhận lệnh do trang web khác gửi."""
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        return urlsplit(f"//{host}").hostname in ("localhost", "127.0.0.1") \
            and (origin is None or urlsplit(origin).netloc == host)

    def reply(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self, limit):
        size = self.headers.get("Content-Length", "")
        if not size.isdigit() or int(size) > limit:
            self.close_connection = True
            raise BadRequest(f"Dữ liệu gửi lên quá lớn, tối đa {limit // 1_000_000} MB.")
        return self.rfile.read(int(size))

    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/video/"):
            return super().do_GET()
        if not self.local():
            return self.reply({"error": "Chỉ dùng được trên chính máy này."}, 403)
        route = [unquote(p) for p in path.split("/")[3:]]
        if route == ["state"]:
            return self.reply(state())
        if route == ["job"]:
            return self.reply({"job": current.view() if current else None})
        if len(route) == 2 and route[0] == "photo" and route[1] in photos():
            return self.send_media(jobs.INPUT / route[1])
        if len(route) == 3 and route[0] == "file" and NAME.fullmatch(route[1]):
            target = jobs.file_path(route[1], route[2])
            if target and target.is_file():
                return self.send_media(target)
        self.reply({"error": "Không có địa chỉ này."}, 404)

    def do_POST(self):
        try:
            if not self.local():
                return self.reply({"error": "Chỉ dùng được trên chính máy này."}, 403)
            kind, path = self.headers.get_content_type(), urlsplit(self.path).path
            if path == "/api/video/photo" and kind.startswith("image/"):
                return self.reply(save_photo(self.body(MAX_PHOTO)))
            if kind != "application/json":
                return self.reply({"error": "Yêu cầu không hợp lệ."}, 415)
            data = json.loads(self.body(MAX_JSON) or b"{}")
            if not isinstance(data, dict):
                raise BadRequest("Yêu cầu không hợp lệ.")
            if path == "/api/video/start":
                return self.reply({"job": start(data)})
            if path == "/api/video/cancel":
                if current and current.thread.is_alive():
                    current.cancel()
                    current.thread.join(10)
                return self.reply({"job": current.view() if current else None})
            self.reply({"error": "Không có địa chỉ này."}, 404)
        except ValueError as error:   # gồm BadRequest, JobError, ScriptError và JSON hỏng
            self.reply({"error": str(error)}, 400)

    def send_media(self, path):
        """Gửi file, có hỗ trợ Range để tua được video."""
        size = path.stat().st_size
        first, last, status = 0, size - 1, 200
        wanted = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if wanted and (wanted[1] or wanted[2]):
            if wanted[1]:
                first = int(wanted[1])
                last = min(int(wanted[2]), last) if wanted[2] else last
            else:
                first = max(0, size - int(wanted[2]))
            if first > last:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Length", str(last - first + 1))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.end_headers()
        with path.open("rb") as file:
            file.seek(first)
            left = last - first + 1
            try:
                while left > 0 and (block := file.read(min(left, 1 << 18))):
                    self.wfile.write(block)
                    left -= len(block)
            except ConnectionError:   # trình duyệt bỏ dở khi tua
                self.close_connection = True


def main():
    parser = argparse.ArgumentParser(description="FPT Tech Pulse kèm phần tạo video")
    parser.add_argument("--port", type=int, default=5173)
    args = parser.parse_args()
    ThreadingHTTPServer.allow_reuse_address = os.name != "nt"   # Windows: không cho hai máy chủ chung một cổng
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        sys.exit(f"LỖI: cổng {args.port} đang có chương trình khác dùng. Tắt nó, hoặc thêm --port 5174.")
    print(f"Bản tin:   http://localhost:{args.port}/\nTạo video: http://localhost:{args.port}/video/\n"
          "Nhấn Ctrl+C để tắt.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if current:
            current.cancel()


if __name__ == "__main__":
    main()
