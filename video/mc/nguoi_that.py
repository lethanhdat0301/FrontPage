"""Người dẫn như thật: InfiniteTalk trên server GPU cho ảnh chân dung nói theo giọng đọc.

Kết quả là lam-viec/nguoi/<số khung>.webp cho thoi-su.js. Ảnh trường quay có sẵn: chỉ tạo vùng quanh người rồi ghép mềm
viền vào đúng chỗ cũ. Ảnh khác: tách người khỏi nền trên máy này.
"""
import hashlib, io, json, shutil, urllib.request, wave
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import imageio_ffmpeg, numpy as np, soundfile as sf
from PIL import Image, ImageOps

import gpu_tu_xa

FPS, SR = 25, 48000
DAI_NHAT, NGAN_NHAT = 40, 4        # giây mỗi đoạn: dài hơn dễ lệch màu, InfiniteTalk cần hơn 81 khung hình
TACH_NEN = ("https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx",
            "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828")
VUNG = [674, 0, 823, 941]          # x, y, rộng, cao của người dẫn trong ảnh trường quay; tỉ lệ 8:7 đúng khung 896x1024 của InfiniteTalk
RONG_TRUONG_QUAY = 1672            # VUNG tính theo ảnh trường quay rộng chừng này
HOA = 10                           # số khung hòa hai đoạn vào nhau, vì đoạn nào cũng bắt đầu lại từ dáng trong ảnh
MO_TA_TRUONG_QUAY = (
    "A professional female television news anchor sits at a studio desk and speaks directly to the camera. Her lips, jaw and cheeks move "
    "clearly and naturally with every word. Her eyes are lively: she blinks naturally, keeps eye contact, and gently raises her eyebrows on "
    "key points. She has a warm, friendly expression, with a soft genuine smile at pauses and at the end of sentences. Subtle natural head "
    "nods and small shoulder movements, relaxed breathing, hands resting calmly together on the desk. Static camera, steady studio lighting, "
    "the blue studio background stays completely still.")
MO_TA = ("A professional television news presenter speaks directly to the camera in a calm, confident manner. The presenter makes "
         "natural, moderate hand gestures to emphasize key points, then returns the hands to a relaxed position. Subtle head nods, "
         "natural blinking, attentive eyes, friendly expression. Upper body stays facing the camera. Static camera, steady studio "
         "lighting, unchanged plain background.")


class TachNen:
    """Robust Video Matting. Nhớ khung trước nên viền không nhấp nháy; phải đưa khung hình vào theo thứ tự."""

    def __init__(self):
        import onnxruntime as ort
        path = Path(__file__).resolve().parent.parent / "work" / "tach-nen.onnx"
        if not path.is_file():
            print("  tải model tách nền (15 MB)...", flush=True)
            data = urllib.request.urlopen(TACH_NEN[0], timeout=60).read()
            if hashlib.sha256(data).hexdigest() != TACH_NEN[1]:
                raise ValueError("model tách nền tải về không đúng bản")
            path.parent.mkdir(parents=True, exist_ok=True)
            tam = path.with_suffix(".tam"); tam.write_bytes(data); tam.replace(path)
        self.net = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.quen()

    def quen(self):
        self.nho = [np.zeros((1, 1, 1, 1), np.float32)] * 4

    def __call__(self, anh):
        """Mảng RGB uint8 -> ảnh RGBA."""
        x = (anh.astype(np.float32) / 255).transpose(2, 0, 1)[None]
        ti_le = np.array([min(1, 400 / max(anh.shape[:2]))], np.float32)
        mau, a, *self.nho = self.net.run(None, {"src": x, **{f"r{i}i": r for i, r in enumerate(self.nho, 1)}, "downsample_ratio": ti_le})
        return Image.fromarray((np.concatenate([mau, a], 1)[0].transpose(1, 2, 0).clip(0, 1) * 255).round().astype(np.uint8), "RGBA")

    def anh_tinh(self, anh):
        self.quen()
        for _ in range(6):         # cho bộ nhớ ổn định
            ra = self(anh)
        self.quen()
        return ra


def cat_khung(photo, tach):
    """Cắt ảnh quanh người, từ đầu tới ngang hông. Phần dưới sẽ khuất sau bàn."""
    anh = ImageOps.exif_transpose(Image.open(photo))
    if anh.mode in ("RGBA", "LA", "P"):
        anh = anh.convert("RGBA"); anh = Image.alpha_composite(Image.new("RGBA", anh.size, "white"), anh)
    anh = anh.convert("RGB"); anh.thumbnail((2000, 2000), Image.LANCZOS)
    khung = tach.anh_tinh(np.asarray(anh)).getchannel("A").point(lambda v: 255 * (v > 127)).getbbox()
    if not khung or khung[2] - khung[0] < 150:
        raise ValueError("không tìm thấy người trong ảnh, hãy chọn ảnh nửa người, nhìn thẳng")
    x0, y0, x1, _ = khung; rong = x1 - x0; giua = (x0 + x1) / 2
    tren = max(0, y0 - .08 * rong)
    o = (max(0, giua - .73 * rong), tren, min(anh.width, giua + .73 * rong), min(anh.height, tren + 1.7 * rong))
    anh = anh.crop(tuple(round(v) for v in o))
    k = min(1, 1280 / max(anh.size))
    return anh.resize((round(anh.width * k), round(anh.height * k)), Image.LANCZOS)


def chia_doan(tong, canh, cau, gpus=4):
    """Chia `tong` khung hình thành các đoạn [đầu, cuối). Ưu tiên cắt lúc đổi cảnh, không có thì giữa hai câu.

    canh: giây bắt đầu của từng cảnh. cau: [(bắt đầu, kết thúc)] của từng câu.
    """
    gioi_han = min(DAI_NHAT, max(12, tong / FPS / gpus * 1.15)) * FPS
    doi_canh = [round(t * FPS) for t in canh[1:]]
    giua_cau = [round((a[1] + b[0]) / 2 * FPS) for a, b in zip(cau, cau[1:])]
    moc, dau = [0], 0
    while tong - dau > gioi_han:
        for ds in (doi_canh, giua_cau):
            vua = [x for x in ds if dau + NGAN_NHAT * FPS <= x <= min(dau + gioi_han, tong - NGAN_NHAT * FPS)]
            if vua:
                break
        if not vua:                # một câu dài hơn giới hạn: lấy chỗ nghỉ gần nhất phía sau
            vua = [min((x for x in giua_cau if dau + gioi_han < x <= tong - NGAN_NHAT * FPS), default=None)]
            if vua[0] is None:
                break
        dau = max(vua); moc.append(dau)
    return list(zip(moc, [*moc[1:], tong]))


def _wav(mau):
    ra = io.BytesIO()
    with wave.open(ra, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mau.clip(-1, 1) * 32767).astype("<i2").tobytes())
    return ra.getvalue()


def _thu_muc(W):
    ra = W / "nguoi"
    shutil.rmtree(ra, ignore_errors=True); ra.mkdir()
    return ra


def xem_truoc(W, photo):
    """Một hình đứng yên, để xem bố cục mà không cần server GPU."""
    tach = TachNen()
    tach.anh_tinh(np.asarray(cat_khung(photo, tach))).save(_thu_muc(W) / "00000.webp", quality=92)


def ghep_mem(rong, cao, toan_rong, toan_cao):
    """Cách đặt khung hình rong x cao vào vùng tỉ lệ toan_rong:toan_cao mà InfiniteTalk đã cắt giữa.

    Trả về (cỡ vùng, vị trí khung hình, mặt nạ): viền mờ dần để không lộ vết ghép, trừ mép trên và dưới của ảnh gốc.
    """
    k = min(toan_rong / rong, toan_cao / cao)
    co = max(rong, round(toan_rong / k)), max(cao, round(toan_cao / k))
    x, y = (np.minimum(np.arange(n), np.arange(n)[::-1]) / (rong * .07) for n in (rong, cao))
    if co[1] - cao < cao * .02:
        y = np.ones(cao)
    m = np.clip(np.minimum(x[None], y[:, None]), 0, 1)
    return co, ((co[0] - rong) // 2, (co[1] - cao) // 2), Image.fromarray((m * m * (3 - 2 * m) * 255).round().astype(np.uint8))


def tao(W, D, photo, che_do, truong_quay=False):
    """Tạo hình người nói cho phần sau cảnh mở đầu. truong_quay: ảnh là TRUONG_QUAY, người ngồi sẵn trong đó."""
    dau = round(D["mo"] * FPS); tong = round(D["dai"] * FPS) - dau; lech = dau / FPS
    giong, _ = sf.read(W / "giong.wav", dtype="float32"); giong = giong[dau * SR // FPS:]
    giong = np.pad(giong, (0, max(0, tong * SR // FPS - len(giong))))
    chan_dung = io.BytesIO()
    if truong_quay:
        x, y, rong, cao = VUNG; tach = None
        anh = Image.open(photo).convert("RGB"); k = anh.width / RONG_TRUONG_QUAY   # ảnh nét hơn thì cắt to hơn, cùng một chỗ
        nguoi = anh.crop(tuple(round(v * k) for v in (x, y, x + rong, y + cao))).resize((896, 1024), Image.LANCZOS)
    else:
        tach = TachNen(); nguoi = cat_khung(photo, tach)
    nguoi.save(chan_dung, "JPEG", quality=95, subsampling=0)
    gpus = gpu_tu_xa.cau_hinh()["gpus"]
    doan = [(f"doan-{i:03d}", _wav(giong[a * SR // FPS:b * SR // FPS]), b - a)
            for i, (a, b) in enumerate(chia_doan(tong, [c.get("cat", c["a"]) - lech for c in D["canh"]], [(c["start"] - lech, c["end"] - lech) for c in D["cau"]], gpus))]
    tuy_chon = {"mode": che_do, "size": "720", "seed": 42, "prompt": MO_TA_TRUONG_QUAY if truong_quay else MO_TA}
    ma = hashlib.sha256(b"".join([chan_dung.getvalue(), json.dumps(tuy_chon).encode(), *(w for _, w, _ in doan)])).hexdigest()[:16]
    kho = W / f"gpu-{ma}"; kho.mkdir(exist_ok=True)       # hình đã lấy về: đổi bảng hay phụ đề thì không phải tạo lại
    if not all((kho / f"{name}.mkv").is_file() for name, _, _ in doan):
        print(f"  tạo hình {tong / FPS:.0f} giây, {len(doan)} đoạn (InfiniteTalk, 720p, {che_do})", flush=True)
        (W / "viec-gpu").write_text(ma, "utf-8")          # để nút Dừng biết phải dừng việc nào trên server
        gpu_tu_xa.chay(ma, chan_dung.getvalue(), doan, tuy_chon, kho)
        (W / "viec-gpu").unlink()
    print("  ghép người dẫn vào trường quay...", flush=True)
    ra, n, luu, truoc = _thu_muc(W), dau, deque(), None
    with ThreadPoolExecutor(4) as nhom:                    # nén ảnh song song với tách nền
        for name, _, can in doan:
            doc = imageio_ffmpeg.read_frames(str(kho / f"{name}.mkv")); rong, cao = next(doc)["size"]
            co = 0
            if truong_quay:
                co_vung, cho, mat_na = ghep_mem(rong, cao, *VUNG[2:])
            else:
                tach.quen()
            for khung in doc:
                anh = np.frombuffer(khung, np.uint8).reshape(cao, rong, 3)
                if truong_quay:
                    hinh = Image.fromarray(anh).convert("RGBA"); hinh.putalpha(mat_na)
                    anh = Image.new("RGBA", co_vung); anh.paste(hinh, cho)
                else:
                    anh = tach(anh)
                if truoc and co < HOA and truoc.size == anh.size:
                    anh = Image.blend(truoc, anh, (co + 1) / (HOA + 1))
                luu.append(nhom.submit(anh.save, ra / f"{n:05d}.webp", quality=90, method=2))
                if len(luu) > 16:
                    luu.popleft().result()
                n += 1; co += 1
                if n % 25 == 0:
                    print(f"  {n - dau}/{tong}", flush=True)
                if co == can:
                    break
            doc.close(); truoc = anh
            if co < can - 2:
                raise ValueError(f"{name}: server trả về {co} khung hình, cần {can}")
            for _ in range(can - co):                      # làm tròn thiếu một, hai khung thì lặp khung cuối
                luu.append(nhom.submit(anh.save, ra / f"{n:05d}.webp", quality=90, method=2)); n += 1
        for viec in luu:
            viec.result()
