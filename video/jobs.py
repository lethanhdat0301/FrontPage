"""Chạy từng việc tạo video (một việc một lúc) trong tiến trình con và theo dõi tiến độ."""
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import requests
from PIL import Image

import kich_ban

MC = Path(__file__).resolve().parent / "mc"
sys.path.insert(0, str(MC))
import gpu_tu_xa

ROOT = Path(__file__).resolve().parent
OUTPUT, WORK, INPUT = ROOT / "output", ROOT / "work", ROOT / "input"
STUDIO_PHOTO = "truong-quay-polo-cam.jpg"    # nhân vật do AI tạo, áo polo cam, ngồi sẵn trong trường quay
PHOTOS = {STUDIO_PHOTO: MC / "assets" / STUDIO_PHOTO, "mc-ao.jpg": MC / "assets" / "mc-ao.jpg"}
ISSUE = ROOT.parent / "web" / "issue.js"
WEEKLY = ROOT.parent / "web" / "issue-tuan.js"   # bản tin tuần kèm lời đọc riêng cho video, có thể không có
DAILY = ROOT.parent / "web" / "issue-ngay.js"    # bản tin ngày, có thể không có
FRAMES = re.compile(r"^\s*(\d+)/(\d+)$")
MAX_IMAGE = 15_000_000


class JobError(ValueError):
    pass


def video_id(name, *content):
    """Cùng nội dung và thiết lập thì cùng thư mục: chạy lại dùng tiếp phần đã làm."""
    key = json.dumps(content, ensure_ascii=False, sort_keys=True)
    return f"{name}-{hashlib.sha256(key.encode()).hexdigest()[:8]}"


def fetch_image(url):
    """Tải ảnh của bài gốc (địa chỉ lấy từ issue.js), lưu thành JPEG. Trả về đường dẫn."""
    target = WORK / "anh" / f"{hashlib.sha256(url.encode()).hexdigest()[:16]}.jpg"
    if target.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, timeout=(10, 20), stream=True, headers={"User-Agent": "Mozilla/5.0"}) as reply:
        reply.raise_for_status()
        data = reply.raw.read(MAX_IMAGE + 1, decode_content=True)
    if len(data) > MAX_IMAGE:
        raise OSError("ảnh quá lớn")
    image = Image.open(io.BytesIO(data)).convert("RGB")
    image.thumbnail((1600, 1600), Image.LANCZOS)
    tmp = target.with_suffix(".tmp")
    image.save(tmp, "JPEG", quality=90)
    tmp.replace(target)
    return target


class Job:
    def __init__(self, step, title, folder, work):
        self.step, self.title, self.folder = step, title, folder
        self.state, self.progress, self.log = "running", None, deque(maxlen=300)
        self.started, self.ended, self.process, self.cancelled = time.time(), None, None, False
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._run, args=(work,), daemon=True)

    def _run(self, work):
        try:
            work(self)
            state = "done"
        except Exception as error:   # mọi lỗi đều phải hiện ra trang, không để việc treo ở "đang chạy"
            self.say("Đã dừng." if self.cancelled else str(error) or type(error).__name__)
            state = "failed"
        self.ended = time.time()
        self.state = "cancelled" if self.cancelled else state

    def say(self, line):
        self.log.append(line)

    def command(self, args):
        """Chạy một chương trình con, đọc từng dòng nó in ra."""
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        group = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        with self.lock:
            if self.cancelled:
                raise JobError("Đã dừng.")
            self.process = subprocess.Popen([sys.executable, *map(str, args)], cwd=ROOT, env=env, text=True,
                                            encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **group)
        for line in self.process.stdout:
            line = line.rstrip()
            frames = FRAMES.match(line)
            if frames:
                self.progress = round(int(frames[1]) / int(frames[2]), 3)
            elif line:
                self.progress = None
                self.say(line)
        if self.process.wait():
            raise JobError(f"Bước này dừng với mã lỗi {self.process.returncode}. Xem các dòng phía trên.")

    def cancel(self, server=True):
        """server=False: chỉ dừng trên máy này, server GPU vẫn làm; dựng lại sẽ chờ tiếp."""
        with self.lock:
            self.cancelled = True
            process = self.process
        if process and process.poll() is None:
            if os.name == "nt":   # dừng cả Chrome, node và ffmpeg do tiến trình này mở
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
            else:
                os.killpg(process.pid, signal.SIGTERM)
        if server:
            threading.Thread(target=self._stop_server, daemon=True).start()

    def _stop_server(self):
        """Việc trên server GPU chạy tách khỏi máy này nên phải dừng riêng, để trả GPU."""
        note = self.folder / "lam-viec" / "viec-gpu"
        if note.is_file():
            try:
                gpu_tu_xa.dung_viec(note.read_text("utf-8"))
                note.unlink()
                self.say("Đã báo server GPU dừng việc này.")
            except (gpu_tu_xa.LoiMayChu, OSError) as error:
                self.say(f"Chưa dừng được việc trên server GPU: {error}")

    def view(self):
        return {"id": self.folder.name, "step": self.step, "title": self.title,
                "state": self.state, "progress": self.progress, "log": list(self.log)[-60:],
                "seconds": round((self.ended or time.time()) - self.started), "files": files_of(self.folder)}


def file_path(video, name):
    folder = OUTPUT / video
    return {"video": folder / f"{video}.mp4", "xem": folder / "xem.png",
            "giong": folder / "lam-viec" / "giong.wav"}.get(name)


def files_of(folder):
    """Các file xem được của một video: {tên: thời điểm sửa}. Thời điểm dùng để trình duyệt không lấy bản cũ."""
    paths = {name: file_path(folder.name, name) for name in ("video", "xem", "giong")}
    return {name: int(path.stat().st_mtime) for name, path in paths.items() if path.is_file()}


def finished():
    """Các video đã dựng xong, mới nhất đứng đầu."""
    result = []
    for info in OUTPUT.glob("*/thong-tin.json"):
        files = files_of(info.parent)
        if "video" in files:
            result.append({"id": info.parent.name, **json.loads(info.read_text("utf-8")), "files": files})
    return sorted(result, key=lambda v: -v["files"]["video"])


def photo_path(name):
    return PHOTOS.get(name) or INPUT / name


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def make(page, parts, settings, step, renew):
    """Một việc: đọc giọng, xem trước hoặc dựng video. Trường quay và bảng do Claude vẽ bằng code (thư mục mc/)."""
    look = ["thoi-su"] if settings["presenter"] == "that" else []      # khác kiểu hình thì khác thư mục
    folder = OUTPUT / video_id(kich_ban.slug(page["issue"]), parts, settings, *look)

    def work(job):
        folder.mkdir(parents=True, exist_ok=True)
        images = {}
        wanted = {p["id"] for p in parts} if settings["images"] else set()
        for story in page["stories"]:
            if story["id"] in wanted and story.get("image"):
                try:
                    source = fetch_image(story["image"]["url"])
                    name = f"tin-{story['id']}.jpg"
                    shutil.copyfile(source, folder / name)
                    images[story["id"]] = name
                except (OSError, requests.RequestException, Image.DecompressionBombError) as error:
                    job.say(f"Không lấy được ảnh của {story['image']['source']} cho tin \"{story['short']}\", "
                            f"tin này không có ảnh ({type(error).__name__}).")
        if settings["presenter"] == "that":
            shutil.copyfile(photo_path(settings["photo"]), folder / f"nguoi-dan{Path(settings['photo']).suffix}")
        script = kich_ban.build(page, parts, {**settings, "photo_file": f"nguoi-dan{Path(settings['photo']).suffix}",
                                              "studio": settings["photo"] == STUDIO_PHOTO}, images)
        _write(folder / "kich-ban.json", json.dumps(script, ensure_ascii=False, indent=1))
        _write(folder / "thong-tin.json", json.dumps(
            {"title": settings["title"], "stories": sum(p["id"] is not None for p in parts)}, ensure_ascii=False))
        job.command([ROOT / "mc" / "dung.py", folder, step, *(["--doc-lai"] if renew else [])])

    return Job(step, settings["title"], folder, work)
