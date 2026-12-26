"""Nội dung + ảnh chân dung -> video người dẫn. Trang web/video gọi file này qua
video/server.py; cũng chạy được trực tiếp: python video/heygen/main.py --help."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageOps

import board
import script_text
from api import ApiError, HeyGen
from voice import ENGINES, RATE, VoiceError

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp")
MAX_VIDEO_SECONDS = 480   # HeyGen nhận tối đa 10 phút âm thanh mỗi video
PART_GAP = 0.5            # khoảng nghỉ sau mỗi phần giọng đọc, tính bằng giây
POLL_SECONDS = 10
ZOOM = 1.08               # phóng nhẹ các video chẵn để che chỗ nối, chỉ khi nội dung quá dài


def fail(message):
    sys.exit(f"LỖI: {message}")


def ffmpeg(*args):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                    *map(str, args)], check=True)


def digest(*parts):
    result = hashlib.sha256()
    for part in parts:
        data = part if isinstance(part, bytes) else str(part).encode()
        result.update(len(data).to_bytes(8, "big") + data)
    return result.hexdigest()[:24]


# --- Cấu hình và đầu vào ------------------------------------------------------
def read_settings():
    """Đọc config.env và .env; biến môi trường cùng tên được ưu tiên."""
    values = {}
    for name in ("config.env", ".env"):
        path = ROOT / name
        for line in path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else ():
            key, equals, value = line.partition("=")
            if equals and not line.lstrip().startswith("#"):
                values[key.strip()] = value.strip().strip("\"'")
    settings = {key: os.environ.get(key, value) for key, value in values.items()}
    for key in ("HEYGEN_API_KEY", "ELEVENLABS_API_KEY"):
        settings[key] = settings.get(key) or os.environ.get(key, "")
    missing = [key for key in ("MODEL", "RESOLUTION", "TTS", "PROMPT") if not settings.get(key)]
    if missing:
        fail(f"config.env thiếu {', '.join(missing)}")
    if len(settings["PROMPT"]) > 1200:
        fail(f"PROMPT dài {len(settings['PROMPT'])} ký tự, tối đa 1200")
    if settings["TTS"] not in ENGINES:
        fail(f"TTS phải là {' hoặc '.join(ENGINES)}")
    try:
        settings["MAX_COST_USD"] = float(settings.get("MAX_COST_USD") or 0)
    except ValueError:
        fail("MAX_COST_USD phải là số, dùng dấu chấm cho phần thập phân")
    return settings


def require_key(settings, name):
    if not settings[name]:
        fail(f"chưa có {name}. Chép .env.example thành .env rồi điền khóa vào.")
    return settings[name]


def find_photo(given):
    if given:
        path = Path(given)
        if not path.is_file():
            fail(f"không thấy ảnh {path}")
        return path
    found = sorted(p for p in (ROOT / "input").iterdir() if p.suffix.lower() in PHOTO_TYPES)
    if len(found) != 1:
        fail(f"thư mục input phải có đúng 1 ảnh ({', '.join(PHOTO_TYPES)}), đang có {len(found)}")
    return found[0]


def prepare_photo(source):
    """Xoay đúng chiều, bỏ nền trong suốt và siêu dữ liệu (vị trí chụp...), lưu thành JPEG."""
    try:
        image = ImageOps.exif_transpose(Image.open(source))
        image.load()
    except OSError as error:
        fail(f"không đọc được ảnh {source}: {error}")
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
    image = image.convert("RGB")
    if min(image.size) < 480:
        fail(f"ảnh quá nhỏ ({image.width}x{image.height}), cạnh ngắn cần ít nhất 480 điểm ảnh")
    if min(image.size) < 1080:
        print(f"CẢNH BÁO: ảnh {image.width}x{image.height} hơi nhỏ. "
              "Cạnh ngắn từ 1080 điểm ảnh sẽ cho video nét hơn.")
    image.thumbnail((2880, 2880), Image.LANCZOS)   # bằng cạnh dài của video 2k
    target = WORK / "anh.jpg"
    image.save(target, quality=95, subsampling=0)
    return target


# --- Giọng đọc ----------------------------------------------------------------
def make_voice(parts, settings, renew=False):
    """Mỗi phần nội dung -> một file WAV. Phần đã đọc rồi thì dùng lại, trừ khi renew."""
    engine, files = ENGINES[settings["TTS"]](settings, ROOT), []
    for number, text in enumerate(parts, 1):
        name = digest(text, settings["TTS"], *engine.identity())
        target = WORK / f"giong_{name}.wav"
        if renew or not target.exists():
            raw = WORK / f"giong_{name}.raw"
            engine.speak(text, raw)
            tmp = target.with_suffix(".tmp.wav")
            ffmpeg("-i", raw, "-af", f"apad=pad_dur={PART_GAP}", "-ar", RATE, "-ac", 1,
                   "-c:a", "pcm_s16le", "-bitexact", tmp)
            tmp.replace(target)
            raw.unlink()
        print(f"  giọng đọc {number}/{len(parts)}", flush=True)
        files.append(target)
    return files


def seconds_of(path):
    with wave.open(str(path)) as audio:
        return audio.getnframes() / audio.getframerate()


def join_voice(files, limit=MAX_VIDEO_SECONDS):
    """Nối các phần thành ít file nhất, mỗi file không quá `limit` giây."""
    groups, total = [], 0.0
    for path in files:
        length = seconds_of(path)
        if not groups or total + length > limit:
            groups.append([])
            total = 0.0
        groups[-1].append(path)
        total += length
    joined = []
    for group in groups:
        target = WORK / f"tieng_{digest(*(p.name for p in group))}.wav"
        with wave.open(str(target), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            for path in group:
                with wave.open(str(path)) as audio:
                    out.writeframes(audio.readframes(audio.getnframes()))
        joined.append(target)
    return joined


# --- Video --------------------------------------------------------------------
class Job:
    """Một video trên HeyGen. Mã video được lưu lại để chạy lại không phải trả tiền lần nữa."""

    def __init__(self, audio, photo, settings):
        self.audio, self.photo = audio, photo
        self.seconds = seconds_of(audio)
        self.options = {"model": settings["MODEL"], "resolution": settings["RESOLUTION"],
                        "motion_prompt": settings["PROMPT"]}
        self.name = digest(audio.read_bytes(), photo.read_bytes(),
                           json.dumps(self.options, sort_keys=True))
        self.record = WORK / f"video_{self.name}.json"
        self.video = WORK / f"video_{self.name}.mp4"
        self.state = json.loads(self.record.read_text()) if self.record.exists() else {"attempt": 1}

    def save(self, **changes):
        self.state.update(changes)
        tmp = self.record.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(self.record)

    @property
    def started(self):
        return self.video.exists() or bool(self.state.get("video_id"))

    def body(self):
        return {**self.options,
                "reference_images": [{"type": "asset_id", "asset_id": self.state["photo_id"]}],
                "audio": {"type": "asset_id", "asset_id": self.state["audio_id"]}}

    def upload(self, client, photo_id):
        if "audio_id" not in self.state:
            mp3 = self.audio.with_suffix(".mp3")   # WAV dài vượt giới hạn dung lượng của HeyGen
            ffmpeg("-i", self.audio, "-b:a", "256k", mp3)
            self.save(audio_id=client.upload(mp3), photo_id=photo_id or client.upload(self.photo))
            mp3.unlink()
        return self.state["photo_id"]

    def create(self, client):
        key = f"{self.name}-{self.state['attempt']}"
        self.save(video_id=client.create(self.body(), key))

    def forget(self):
        """Lần này hỏng: lần chạy sau tải lại file và tạo video mới."""
        self.state = {"attempt": self.state["attempt"] + 1}
        self.save()


def make_videos(jobs, settings):
    if all(job.video.exists() for job in jobs):
        return
    client = HeyGen(require_key(settings, "HEYGEN_API_KEY"))
    new = [job for job in jobs if not job.started]
    if new:
        photo_id, cost = None, 0.0
        for job in new:
            photo_id = job.upload(client, photo_id)
        limit = settings["MAX_COST_USD"]
        try:
            cost = sum(client.price(job.body(), job.seconds) for job in new)
            print(f"  HeyGen báo giá: {cost:.2f} USD", flush=True)
        except ApiError as error:
            if error.code != "not_estimable":
                raise
            if limit:
                fail("HeyGen không báo giá trước được cho tài khoản này nên không kiểm tra được "
                     "MAX_COST_USD. Đặt MAX_COST_USD=0 trong config.env để bỏ qua bước này.")
        if limit and cost > limit:
            fail(f"giá {cost:.2f} USD vượt MAX_COST_USD={limit:g}. Chưa tạo video, HeyGen chưa "
                 "tính tiền. Tăng mức này trong config.env rồi chạy lại nếu bạn đồng ý.")
        for job in new:
            job.create(client)

    print("  Đang tạo trên máy chủ HeyGen. Nếu bị ngắt, chạy lại đúng lệnh này để lấy tiếp.",
          flush=True)
    started, waiting, shown = time.time(), [j for j in jobs if not j.video.exists()], {}
    problems = []
    while waiting:
        for job in list(waiting):
            data = client.status(job.state["video_id"])
            if data["status"] == "completed":
                client.download(data["video_url"], job.video)
            elif data["status"] in ("failed", "cancelled"):
                job.forget()
                problems.append(f"{data.get('failure_code')}: {data.get('failure_message')}")
            if data["status"] not in ("pending", "processing"):
                waiting.remove(job)
            if shown.get(job.name) != data["status"]:
                shown[job.name] = data["status"]
                print(f"  video {jobs.index(job) + 1}/{len(jobs)}: {data['status']} "
                      f"({(time.time() - started) / 60:.1f} phút)", flush=True)
        if waiting:
            time.sleep(POLL_SECONDS)
    if problems:
        fail("HeyGen không tạo được video. " + "; ".join(problems))


def add_board(video, data, text, seconds):
    """Thay màn hình xanh trong video bằng bảng; các số hiện ra khi lời đọc nhắc tới."""
    data = {**data, "t_truoc": board.cue(text, data["khi_truoc"], seconds),
            "t_sau": board.cue(text, data["khi_sau"], seconds)}
    folder = WORK / f"bang_{video.stem}"
    frames = board.render(data, ROOT / "assets/bang.html", folder)
    size = next(imageio_ffmpeg.read_frames(str(video)))["size"]
    target = WORK / f"{video.stem}_bang.mp4"
    ffmpeg("-i", video, "-framerate", board.FPS, "-i", frames, "-filter_complex",
           board.filters(*size), "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-crf", "10",
           "-preset", "fast", "-c:a", "copy", target)
    shutil.rmtree(folder, ignore_errors=True)
    return target


def compose(videos, target):
    """Nối các video (nếu có nhiều), gắn nhãn AI, cân bằng âm lượng."""
    width, height = next(imageio_ffmpeg.read_frames(str(videos[0])))["size"]
    inputs, chains, streams = [], [], ""
    for i, video in enumerate(videos):
        inputs += ["-i", video]
        factor = ZOOM if i % 2 else 1.0
        w, h = round(width * factor / 2) * 2, round(height * factor / 2) * 2
        chains.append(f"[{i}:v]scale={w}:{h}:flags=lanczos,"
                      f"crop={width}:{height}:(iw-ow)/2:(ih-oh)/4,setsar=1[v{i}]")
        streams += f"[v{i}][{i}:a]"
    short = min(width, height)
    chains += [
        f"{streams}concat=n={len(videos)}:v=1:a=1[video][audio]",
        f"[{len(videos)}:v]scale={round(short * 0.4 / 2) * 2}:-2[label]",
        f"[video][label]overlay={round(short * 0.03)}:{round(short * 0.03)},format=yuv420p[vout]",
        "[audio]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]"]
    tmp = target.with_suffix(".tmp.mp4")
    ffmpeg(*inputs, "-i", ROOT / "assets/nhan-ai.png", "-filter_complex", ";".join(chains),
           "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-crf", "16", "-preset", "medium",
           "-c:a", "aac", "-b:a", "192k",
           "-metadata", "comment=AI-generated content / Noi dung tao boi AI",
           "-movflags", "+faststart", tmp)
    tmp.replace(target)


# --- Chương trình chính -------------------------------------------------------
def run(args):
    settings = read_settings()
    if args.voices:
        return print(*ENGINES[settings["TTS"]](settings, ROOT).voices(), sep="\n")
    content, plan = Path(args.content), None
    if content.is_dir():   # một thư mục cho mỗi video: noi-dung.txt, bang.json, ảnh (nếu khác)
        folder, content = content, content / "noi-dung.txt"
        if (folder / "bang.json").is_file():
            plan = board.load(folder / "bang.json")
        if not args.photo:
            args.photo = next((str(p) for p in sorted(folder.iterdir())
                               if p.suffix.lower() in PHOTO_TYPES), None)
    if not content.is_file():
        fail(f"không thấy file nội dung {content}")
    try:
        text = content.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        fail(f"{content} không phải UTF-8, hãy lưu lại với bảng mã UTF-8")
    parts = script_text.opening(text) if args.test else script_text.split(text)
    if not parts:
        fail(f"{content} đang trống")
    WORK.mkdir(exist_ok=True)
    OUTPUT.mkdir(exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}{'_thu' if args.test else ''}"

    if args.voice_only:
        print("Tạo giọng đọc", flush=True)
        for number, audio in enumerate(join_voice(make_voice(parts, settings, renew=True)), 1):
            target = OUTPUT / f"giong_{stamp}_{number}.wav"
            shutil.move(audio, target)
            print(f"XONG: {target}")
        print("Ưng giọng này thì chạy lại không có --voice-only, video sẽ dùng đúng bản vừa tạo.")
        return

    started = time.time()
    print("1/4 Kiểm tra ảnh", flush=True)
    source = find_photo(args.photo)
    photo = prepare_photo(source)
    if plan:
        portrait, photo = photo, board.make_scene(photo, WORK / "canh.jpg")
        portrait.unlink()
        settings["PROMPT"] = settings.get("BOARD_PROMPT") or settings["PROMPT"]
        for phrase in (plan["khi_truoc"], plan["khi_sau"]):
            board.cue(" ".join(parts), phrase, 1)   # sai cụm từ thì báo trước khi tốn tiền
    require_key(settings, "HEYGEN_API_KEY")   # báo thiếu khóa trước khi mất công tạo giọng đọc
    print(f"2/4 Tạo giọng đọc ({settings['TTS']})", flush=True)
    voice = make_voice(parts, settings)
    joined = join_voice(voice)
    jobs = [Job(audio, photo, settings) for audio in joined]
    if plan and len(jobs) > 1:
        fail(f"video có bảng chỉ dài tối đa {MAX_VIDEO_SECONDS // 60} phút")
    print(f"3/4 Tạo video {sum(j.seconds for j in jobs):.0f} giây "
          f"({settings['MODEL']}, {settings['RESOLUTION']})", flush=True)
    make_videos(jobs, settings)
    videos = [job.video for job in jobs]
    used = {*joined, *videos, *(job.record for job in jobs)}
    print(f"4/4 {'Ghép bảng, gắn' if plan else 'Gắn'} nhãn AI", flush=True)
    if plan:
        videos = [add_board(videos[0], plan, " ".join(parts), jobs[0].seconds - PART_GAP)]
        # Giữ giọng và video HeyGen gốc: sửa bang.json rồi chạy lại thì không phải trả tiền nữa.
        used, voice = set(videos), []
    target = Path(args.out) if args.out else OUTPUT / f"video_{stamp}.mp4"
    compose(videos, target)
    for path in {photo, *voice, *used}:
        path.unlink(missing_ok=True)
    print(f"XONG sau {(time.time() - started) / 60:.1f} phút: {target}")


def main():
    parser = argparse.ArgumentParser(prog="run", description="Tạo video người dẫn từ văn bản và ảnh")
    parser.add_argument("content", nargs="?", default=str(ROOT / "input/noi-dung.txt"),
                        help="file nội dung hoặc thư mục có noi-dung.txt và bang.json, "
                             "mặc định input/noi-dung.txt")
    parser.add_argument("photo", nargs="?", help="ảnh chân dung, mặc định là ảnh duy nhất trong input/")
    parser.add_argument("--test", action="store_true", help="chỉ làm vài giây đầu để xem thử")
    parser.add_argument("--voice-only", action="store_true", help="chỉ tạo giọng đọc để nghe trước")
    parser.add_argument("--out", help="nơi lưu video, mặc định output/video_<giờ>.mp4")
    parser.add_argument("--voices", action="store_true", help="liệt kê giọng tiếng Việt")
    args = parser.parse_args()
    try:
        run(args)
    except (ApiError, VoiceError, board.BoardError) as error:
        fail(error)
    except KeyboardInterrupt:
        sys.exit("Đã dừng. Chạy lại đúng lệnh cũ để làm tiếp.")


if __name__ == "__main__":
    main()
