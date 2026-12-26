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

ROOT = Path(__file__).resolve().parent
OUTPUT, WORK, INPUT = ROOT / "output", ROOT / "work", ROOT / "input"
ISSUE = ROOT.parent / "web" / "issue.js"
FRAMES = re.compile(r"^\s*(\d+)/(\d+)$")
MAX_IMAGE = 15_000_000


class JobError(ValueError):
    pass


def video_id(engine, week, *content):
    """Cùng nội dung và thiết lập thì cùng thư mục: chạy lại dùng tiếp phần đã làm."""
    key = json.dumps(content, ensure_ascii=False, sort_keys=True)
    return f"tuan-{week}-{engine}-{hashlib.sha256(key.encode()).hexdigest()[:8]}"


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
    def __init__(self, engine, step, title, folder, work):
        self.engine, self.step, self.title, self.folder = engine, step, title, folder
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

    def command(self, args, settings=None):
        """Chạy một chương trình con, đọc từng dòng nó in ra."""
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
               **(settings or {})}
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

    def cancel(self):
        with self.lock:
            self.cancelled = True
            process = self.process
        if process and process.poll() is None:
            if os.name == "nt":   # dừng cả Chrome, node và ffmpeg do tiến trình này mở
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
            else:
                os.killpg(process.pid, signal.SIGTERM)

    def view(self):
        return {"id": self.folder.name, "engine": self.engine, "step": self.step, "title": self.title,
                "state": self.state, "progress": self.progress, "log": list(self.log)[-60:],
                "seconds": round((self.ended or time.time()) - self.started), "files": files_of(self.folder)}


def files_of(folder):
    """Các file xem được của một video: {tên: thời điểm sửa}. Thời điểm dùng để trình duyệt không lấy bản cũ."""
    found = {"video": folder / f"{folder.name}.mp4", "thu": folder / "thu.mp4", "xem": folder / "xem.png",
             "giong": folder / "lam-viec" / "giong.wav"}
    if not found["giong"].is_file():
        found["giong"] = folder / "giong.wav"
    return {name: int(path.stat().st_mtime) for name, path in found.items() if path.is_file()}


def file_path(video, name):
    folder = OUTPUT / video
    path = {"video": folder / f"{video}.mp4", "thu": folder / "thu.mp4", "xem": folder / "xem.png",
            "giong": folder / "lam-viec" / "giong.wav"}.get(name)
    return folder / "giong.wav" if name == "giong" and not path.is_file() else path


def finished():
    """Các video đã dựng xong, mới nhất đứng đầu."""
    result = []
    for info in OUTPUT.glob("*/thong-tin.json"):
        files = files_of(info.parent)
        if "video" in files or "thu" in files:
            result.append({"id": info.parent.name, **json.loads(info.read_text("utf-8")), "files": files})
    return sorted(result, key=lambda v: -max(v["files"].get("video", 0), v["files"].get("thu", 0)))


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def _info(folder, engine, title, parts):
    _write(folder / "thong-tin.json", json.dumps(
        {"title": title, "engine": engine, "stories": sum(p["id"] is not None for p in parts)}, ensure_ascii=False))


def presenter_job(page, parts, settings, step, renew):
    """MC hoạt hình: miễn phí, chạy trên máy này."""
    folder = OUTPUT / video_id("mc", kich_ban.week_number(page["issue"]), parts, settings)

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
                            f"tin này dùng bảng chữ ({type(error).__name__}).")
        script = kich_ban.build(page, parts, settings, images)
        _write(folder / "kich-ban.json", json.dumps(script, ensure_ascii=False, indent=1))
        _info(folder, "mc", settings["title"], parts)
        job.command([ROOT / "mc" / "dung.py", folder, step, *(["--doc-lai"] if renew else [])])

    return Job("mc", step, settings["title"], folder, work)


def portrait_job(page, parts, settings, step):
    """Người thật từ ảnh, qua HeyGen (trả phí)."""
    photo = INPUT / settings["photo"]
    words = settings["words"] if settings["tts"] == "vieneu" else {}
    text = kich_ban.plain_text(parts, words)
    look = {k: settings[k] for k in ("photo", "model", "resolution", "prompt", "tts", "voice")}
    folder = OUTPUT / video_id("heygen", kich_ban.week_number(page["issue"]), text, look)
    target = folder / ("thu.mp4" if step == "thu" else f"{folder.name}.mp4")
    if step != "giong" and target.is_file():
        raise JobError("Video với đúng nội dung và thiết lập này đã có trong danh sách bên dưới. "
                       "Không tạo lại để bạn khỏi trả tiền hai lần.")
    env = {"MODEL": settings["model"], "RESOLUTION": settings["resolution"], "TTS": settings["tts"],
           "VIENEU_VOICE": settings["voice"], "PROMPT": settings["prompt"],
           "MAX_COST_USD": str(settings["max_cost"])}

    def work(job):
        _write(folder / "noi-dung.txt", text)
        _info(folder, "heygen", settings["title"], parts)
        main = [ROOT / "heygen" / "main.py", folder / "noi-dung.txt", photo]
        if step == "giong":
            job.command([*main, "--voice-only"], env)
            made = [Path(line[6:]) for line in job.log if line.startswith("XONG: ")]
            if made:
                shutil.move(made[0], folder / "giong.wav")
        else:
            job.command([*main, "--out", target, *(["--test"] if step == "thu" else [])], env)

    return Job("heygen", step, settings["title"], folder, work)
