"""Người dẫn như thật: InfiniteTalk trên server GPU cho ảnh chân dung nói theo giọng đọc, rồi tách nền trên máy này.

Kết quả là lam-viec/nguoi/00000.webp, 00001.webp... (nền trong suốt), để canh.js đặt người vào sau bàn trong trường quay.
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


def tao(W, D, photo, che_do):
    """Tạo hình người nói cho cả video."""
    tong = round(D["dai"] * FPS)
    giong, _ = sf.read(W / "giong.wav", dtype="float32")
    giong = np.pad(giong, (0, max(0, tong * SR // FPS - len(giong))))
    tach = TachNen(); chan_dung = io.BytesIO(); cat_khung(photo, tach).save(chan_dung, "JPEG", quality=95, subsampling=0)
    gpus = gpu_tu_xa.cau_hinh()["gpus"]
    doan = [(f"doan-{i:03d}", _wav(giong[a * SR // FPS:b * SR // FPS]), b - a)
            for i, (a, b) in enumerate(chia_doan(tong, [c["a"] for c in D["canh"]], [(c["start"], c["end"]) for c in D["cau"]], gpus))]
    tuy_chon = {"mode": che_do, "size": "720", "seed": 42, "prompt": MO_TA}
    ma = hashlib.sha256(b"".join([chan_dung.getvalue(), json.dumps(tuy_chon).encode(), *(w for _, w, _ in doan)])).hexdigest()[:16]
    kho = W / f"gpu-{ma}"; kho.mkdir(exist_ok=True)       # hình đã lấy về: đổi bảng hay phụ đề thì không phải tạo lại
    if not all((kho / f"{name}.mkv").is_file() for name, _, _ in doan):
        print(f"  tạo hình {tong / FPS:.0f} giây, {len(doan)} đoạn (InfiniteTalk, 720p, {che_do})", flush=True)
        (W / "viec-gpu").write_text(ma, "utf-8")          # để nút Dừng biết phải dừng việc nào trên server
        gpu_tu_xa.chay(ma, chan_dung.getvalue(), doan, tuy_chon, kho)
        (W / "viec-gpu").unlink()
    print("  tách người khỏi nền...", flush=True)
    ra, n, luu = _thu_muc(W), 0, deque()
    with ThreadPoolExecutor(4) as nhom:                    # nén ảnh song song với tách nền
        for name, _, can in doan:
            doc = imageio_ffmpeg.read_frames(str(kho / f"{name}.mkv")); rong, cao = next(doc)["size"]
            tach.quen(); co = 0
            for khung in doc:
                anh = tach(np.frombuffer(khung, np.uint8).reshape(cao, rong, 3))
                luu.append(nhom.submit(anh.save, ra / f"{n:05d}.webp", quality=90, method=2))
                if len(luu) > 16:
                    luu.popleft().result()
                n += 1; co += 1
                if n % 25 == 0:
                    print(f"  {n}/{tong}", flush=True)
                if co == can:
                    break
            doc.close()
            if co < can - 2:
                raise ValueError(f"{name}: server trả về {co} khung hình, cần {can}")
            for _ in range(can - co):                      # làm tròn thiếu một, hai khung thì lặp khung cuối
                luu.append(nhom.submit(anh.save, ra / f"{n:05d}.webp", quality=90, method=2)); n += 1
        for viec in luu:
            viec.result()
