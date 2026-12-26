"""Bảng nội dung cạnh người dẫn, khổ ngang 16:9.

HeyGen nhận ảnh có màn hình xanh lá bên trái để người dẫn biết chỗ mà chỉ. Sau đó bảng thật
thay vào chỗ màu xanh, nên tay đưa qua vẫn nằm trước bảng.
"""
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDTH, HEIGHT = 1920, 1080          # hệ tọa độ của bố cục
SCREEN = (80, 140, 1060, 800)       # x, y, rộng, cao của màn hình xanh
MARGIN = 20                         # bảng rộng hơn vùng xanh mỗi phía, để khung hình xê dịch nhẹ không hở
PERSON_X, PERSON_HEIGHT = 1500, 1130
GREEN = (0, 177, 64)
SCALE = 1.5                         # 2880x1620, bằng video 2k
FPS = 25
SHEET = 8                           # số khung hình của bảng vẽ trong một lần mở trình duyệt
FIELDS = ("nhan", "truoc", "sau", "khi_truoc", "khi_sau", "dong")


class BoardError(Exception):
    pass


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise BoardError(f"{path} không đúng định dạng JSON: {error}") from error
    missing = [name for name in FIELDS if not data.get(name)]
    if missing:
        raise BoardError(f"{path} thiếu {', '.join(missing)}")
    return data


def make_scene(photo, target):
    """Ảnh người nền trắng -> phông trường quay khổ ngang có màn hình xanh."""
    person = Image.open(photo).convert("RGB")
    w, h = person.size
    edge = [person.getpixel(p) for p in ((3, 3), (w - 4, 3), (3, h // 2), (w - 4, h // 2))]
    if min(min(pixel) for pixel in edge) < 235:
        raise BoardError("video có bảng cần ảnh người trên nền trắng (đã tách nền)")
    size = round(WIDTH * SCALE), round(HEIGHT * SCALE)
    shade = Image.linear_gradient("L").resize(size)
    wall = Image.composite(Image.new("RGB", size, (214, 219, 229)),
                           Image.new("RGB", size, (243, 245, 249)), shade)
    x, y, sw, sh = (round(v * SCALE) for v in SCREEN)
    shadow = Image.new("L", size, 0)
    ImageDraw.Draw(shadow).rectangle((x, y + 14, x + sw, y + sh + 26), fill=95)
    wall.paste((120, 128, 148), mask=shadow.filter(ImageFilter.GaussianBlur(28)))
    ImageDraw.Draw(wall).rectangle((x, y, x + sw - 1, y + sh - 1), fill=GREEN)
    ph = round(PERSON_HEIGHT * SCALE)
    pw = round(w * ph / h)
    layer = Image.new("RGB", size, "white")
    layer.paste(person.resize((pw, ph), Image.LANCZOS),
                (round(PERSON_X * SCALE - pw / 2), size[1] - ph))
    ImageChops.multiply(wall, layer).save(target, quality=95, subsampling=0)
    return target


def cue(text, phrase, seconds):
    """Ước lượng lúc đọc tới `phrase`, theo vị trí của nó trong lời đọc."""
    at = text.lower().find(phrase.lower())
    if at < 0:
        raise BoardError(f"lời đọc không có cụm '{phrase}' ghi trong bang.json")
    return round(max(0.4, seconds * at / len(text)), 2)


def _browser():
    names = ("chrome", "google-chrome", "chromium", "chromium-browser", "msedge")
    found = [shutil.which(name) for name in names]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        for tail in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            path = Path(os.environ.get(base, "")) / tail
            found.append(str(path) if os.environ.get(base) and path.is_file() else None)
    for path in filter(None, found):
        return path
    raise BoardError("cần Chrome hoặc Edge để vẽ bảng")


def render(data, template, folder):
    """Vẽ bảng thành chuỗi ảnh PNG, tới khi mọi chuyển động đã xong."""
    folder.mkdir(parents=True, exist_ok=True)
    page = folder / "bang.html"
    page.write_text(template.read_text(encoding="utf-8").replace(
        "/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    browser, count = _browser(), int((data["t_sau"] + 1.6) * FPS) + 1
    width, height = SCREEN[2] + 2 * MARGIN, SCREEN[3] + 2 * MARGIN

    moving = [(0, 1.8), (data["t_truoc"], data["t_truoc"] + 1.3), (data["t_sau"] - 0.3, count)]
    drawn = [n for n in range(count) if any(a <= n / FPS <= b + 1 / FPS for a, b in moving)]

    def shoot(first):
        """Một lần mở trình duyệt chụp SHEET khung hình xếp dọc, rồi cắt ra."""
        numbers = drawn[first:first + SHEET]
        sheet, image = folder / f"to_{first}.html", folder / f"to_{first}.png"
        sheet.write_text("<!doctype html><style>*{margin:0}iframe{display:block;border:0}</style>" + "".join(
            f'<iframe src="bang.html#{n / FPS}" width="{width}" height="{height}"></iframe>'
            for n in numbers), encoding="utf-8")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run(
                [browser, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                 f"--user-data-dir={profile}", f"--force-device-scale-factor={SCALE}",
                 f"--window-size={width},{height * len(numbers)}", f"--screenshot={image}",
                 sheet.resolve().as_uri()],
                check=True, capture_output=True, timeout=90)
        if not image.is_file():
            raise BoardError("trình duyệt không vẽ được bảng")
        w, h = round(width * SCALE), round(height * SCALE)
        with Image.open(image) as whole:
            whole = whole.convert("RGB")
            for row, n in enumerate(numbers):
                whole.crop((0, row * h, w, (row + 1) * h)).save(folder / f"{n:04d}.png", compress_level=1)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(shoot, range(0, len(drawn), SHEET)))
    for n in sorted(set(range(count)) - set(drawn)):   # lúc bảng đứng yên thì dùng lại khung trước
        shutil.copyfile(folder / f"{n - 1:04d}.png", folder / f"{n:04d}.png")
    return folder / "%04d.png"


def filters(width, height):
    """Bộ lọc ffmpeg: [0] là video HeyGen, [1] là chuỗi ảnh bảng."""
    fx, fy = width / WIDTH, height / HEIGHT
    x, y = round((SCREEN[0] - MARGIN) * fx / 2) * 2, round((SCREEN[1] - MARGIN) * fy / 2) * 2
    w = round((SCREEN[2] + 2 * MARGIN) * fx / 2) * 2
    h = round((SCREEN[3] + 2 * MARGIN) * fy / 2) * 2
    # Cắt dư 4 điểm ảnh rồi mới tách màu: chromakey tính sai ở các điểm ảnh sát mép.
    return (f"[0:v]split[full][part];[part]crop={w + 8}:{h + 8}:{x - 4}:{y - 4},"
            f"chromakey=0x00B140:0.11:0.06,despill=type=green,crop={w}:{h}:4:4[front];"
            f"[1:v]scale={w}:{h}:flags=lanczos,tpad=stop=-1:stop_mode=clone[board];"
            "[board][front]overlay=shortest=1[done];"
            f"[full][done]overlay={x}:{y},format=yuv420p[v]")
