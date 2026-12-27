"""Dựng video bản tin từ kich-ban.json: kiểu "thoi_su" (người dẫn như thật, thoi-su.js) hoặc bảng và MC hoạt hình (canh.js).

  python dung.py <thư mục> giong            đọc lời, lấy mốc từng từ (chỉ đọc lại câu đã đổi)
  python dung.py <thư mục> xem [giây,...]   ảnh xem trước -> xem.png (bỏ trống: tự chọn các lúc có mục mới)
  python dung.py <thư mục> video            dựng đủ -> <tên thư mục>.mp4

Thêm --doc-lai để bỏ giọng đã lưu của các câu trong kịch bản và đọc lại từ đầu.
Trang web/video gọi file này qua video/server.py.
"""
import base64, difflib, hashlib, json, mimetypes, os, re, shutil, subprocess, sys, unicodedata
from pathlib import Path
import imageio_ffmpeg, numpy as np, soundfile as sf

MC = Path(__file__).resolve().parent
KHO_GIONG = MC.parent / "work" / "cau"      # giọng từng câu, dùng chung cho mọi video: nghe thử rồi dựng thì ra đúng giọng đã nghe
WHISPER = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
FF = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
MO_DAU, LUOT = 3.2, 1.0                   # kiểu thời sự: giây của cảnh mở đầu, rồi giây lướt vào trường quay
TRUONG_QUAY = MC.parents[1] / "web" / "autovtv" / "assets" / "host.jpg"
LOAI = {"tin", "chu", "the", "danh_sach", "cot", "duong", "so", "so_sanh", "anh", "tu_ve"}


def dung(msg):
    sys.exit("LỖI: " + msg)


def chuan(w):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", w).lower())


def tach(cau):
    """'{ChatGPT|chát gi pi ti} ra mắt' -> [(chữ hiện, [từ đọc])...]"""
    ra = []
    for m in re.finditer(r"\{([^|{}]+)\|([^{}]+)\}([^\s\w]*)|(\S+)", cau):
        ra.append((m[1] + m[3], m[2].split()) if m[1] else (m[4], [m[4]]))
    return ra


def doc_loi(cau):
    """Lời đưa cho VieNeu. Trong cách đọc, các chữ hoa rời ("A I") là đánh vần kiểu Anh; <en> là dấu của VieNeu cho việc này."""
    danh_van = lambda m: f"<en>{m[0].lower()}</en>"
    return re.sub(r"\{[^|{}]+\|([^{}]+)\}", lambda m: re.sub(r"\b[A-Z](?: [A-Z])+\b", danh_van, m[1]), cau)


def tai_kich_ban(P):
    f = P / "kich-ban.json"
    if not f.is_file():
        dung(f"không thấy {f}")
    try:
        kb = json.loads(f.read_text("utf-8-sig"))
    except json.JSONDecodeError as e:
        dung(f"kich-ban.json sai cú pháp ở dòng {e.lineno}: {e.msg}")
    if not kb.get("canh"):
        dung("kich-ban.json phải có 'canh'")
    for i, c in enumerate(kb["canh"], 1):
        b = c.get("bang") or {}
        if isinstance(c.get("loi"), str):
            c["loi"] = [c["loi"]]
        if not c.get("loi"):
            dung(f"cảnh {i} thiếu 'loi'")
        if b.get("loai") not in LOAI:
            dung(f"cảnh {i}: loại bảng '{b.get('loai')}' không có. Dùng: {', '.join(sorted(LOAI))}")
        if not b.get("muc"):
            dung(f"cảnh {i}: bảng thiếu 'muc'")
        need = {"cot": ("ten", "so"), "duong": ("ten", "so"), "so": ("so",), "so_sanh": ("ten",),
                "anh": ("tep",), "tin": (), "tu_ve": ()}.get(b["loai"], ("chu",))
        for m in b["muc"]:
            for k in need:
                if k not in m:
                    dung(f"cảnh {i} ({b['loai']}): có mục thiếu '{k}'")
    return kb


# ---------- giọng ----------
def lam_giong(P, W, kb, doc_lai=False):
    ten, cao = kb.get("giong", "Mai Anh"), float(kb.get("cao_do", 1.09))
    kho = KHO_GIONG; kho.mkdir(parents=True, exist_ok=True)
    vua_doc = set()
    t = MO_DAU + LUOT + .1 if thoi_su(kb) else .5          # kiểu thời sự: vào trường quay rồi mới nói
    eng, out, marks = None, [np.zeros(int(SR * t), np.float32)], []
    for ci, c in enumerate(kb["canh"]):
        for li, cau in enumerate(c["loi"]):
            loi = doc_loi(cau)
            f = kho / (hashlib.sha1(f"{ten}|{cao}|{loi}".encode()).hexdigest()[:16] + ".wav")
            if not f.is_file() or (doc_lai and f not in vua_doc):
                vua_doc.add(f)
                if eng is None:
                    print("  nạp VieNeu...", flush=True)
                    from vieneu import Vieneu
                    eng = Vieneu(device="cpu")
                    if not eng.resolve_voice_name(ten):
                        dung(f"VieNeu không có giọng '{ten}'")
                print("  đọc:", loi[:70], flush=True)
                a = np.asarray(eng.infer(loi, voice=ten), np.float32).reshape(-1)
                on = np.flatnonzero(np.abs(a) > .012)
                if not len(on):
                    dung(f"VieNeu không đọc được: {loi}")
                a = a[max(0, on[0] - eng.sample_rate // 25):on[-1] + eng.sample_rate // 12]
                tam, moi = f.with_suffix(".goc.wav"), f.with_suffix(".moi.wav"); sf.write(tam, a, eng.sample_rate)
                loc = "" if abs(cao - 1) < .005 else (f"rubberband=pitch={cao}:pitchq=quality:formant=shifted:transients=smooth,"
                                                       "equalizer=f=4500:t=q:w=1:g=1.5,")
                subprocess.run([FF, "-y", "-loglevel", "error", "-i", tam, "-af", loc + f"aresample={SR}", "-ac", "1",
                                "-c:a", "pcm_s16le", moi], check=True)
                moi.replace(f); tam.unlink()   # chỉ đổi tên khi đã ghi xong, để bị dừng giữa chừng không để lại file hỏng
            a, _ = sf.read(f, dtype="float32")
            cuoi = li == len(c["loi"]) - 1
            nghi = float(c.get("nghi", .6)) if cuoi else .4
            marks.append({"canh": ci, "cau": cau, "start": round(t, 3), "end": round(t + len(a) / SR, 3)})
            out += [a, np.zeros(int(SR * nghi), np.float32)]
            t += len(a) / SR + nghi
    v = np.concatenate(out)
    sf.write(W / "giong.wav", v / np.abs(v).max() * .9, SR)
    lay_tu(W, marks, kb.get("nghe_lai", True))


def lay_tu(W, marks, nghe_lai=True):
    """Khớp từ trong kịch bản với từ Whisper nghe được; chỗ không khớp thì chia đều theo độ dài chữ."""
    nghe = []
    if nghe_lai:
        print("  Whisper nghe lại...", flush=True)
        r = subprocess.run([sys.executable, MC / "nghe.py", W / "giong.wav", W / "nghe.json", WHISPER],
                           env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            print("  CẢNH BÁO: Whisper lỗi, dùng mốc ước lượng.", r.stderr.strip()[-300:])
        else:
            nghe = json.loads((W / "nghe.json").read_text("utf-8"))
    else:
        print("  CẢNH BÁO: bỏ qua bước nghe lại, mốc từng từ chỉ là ước lượng và phát âm chưa được kiểm.")
    ds, lech = [], []
    for mi, m in enumerate(marks):
        kb_tu = [(hi, w) for hi, (_, ws) in enumerate(tach(m["cau"])) for w in ws if chuan(w)]
        ng = [x for x in nghe if m["start"] + .03 < x[2] <= m["end"] + .3 and chuan(x[0])]   # theo lúc dứt từ: Whisper hay kéo từ đầu câu sang khoảng nghỉ
        t = [None] * len(kb_tu)
        A, B = [chuan(w) for _, w in kb_tu], [chuan(x[0]) for x in ng]
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
            if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    t[i] = [max(ng[j][1], m["start"]), min(max(ng[j][2], ng[j][1] + .06), m["end"])]
            if op != "equal" and ng and not any(ch.isdigit() for w in B[j1:j2] for ch in w):   # "ba" -> "3" không phải đọc sai
                lech.append(f"    câu {mi + 1}: viết '{' '.join(w for _, w in kb_tu[i1:i2])}' -> nghe '{' '.join(x[0] for x in ng[j1:j2]) or '(không rõ)'}'")
        i = 0
        while i < len(t):
            if t[i]:
                i += 1; continue
            j = i
            while j < len(t) and not t[j]:
                j += 1
            a = t[i - 1][1] if i else m["start"]; b = t[j][0] if j < len(t) else m["end"]
            if b - a < .05 * (j - i) and i:          # không còn chỗ trống: mượn của từ trước
                a = t[i - 1][0] + (t[i - 1][1] - t[i - 1][0]) / (j - i + 1); t[i - 1][1] = a
            d = [len(w) + 1.5 for _, w in kb_tu[i:j]]; x = a
            for k, dd in enumerate(d):
                y = x + max(.02, b - a) * dd / sum(d); t[i + k] = [x, y]; x = y
            i = j
        m["tu"] = [[w, round(p[0], 3), round(p[1], 3), hi] for (hi, w), p in zip(kb_tu, t)]
        ds += m["tu"]
    (W / "moc.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), "utf-8")
    print(f"  {len(ds)} từ, dài {marks[-1]['end']:.1f} giây")
    if lech:
        print("  Chỗ Whisper nghe khác kịch bản (xem có phải đọc sai không):\n" + "\n".join(lech))
    elif nghe:
        print("  Whisper nghe đúng toàn bộ.")


# ---------- ghép mốc với bảng ----------
def nhung(tep):
    """Ảnh thành data URI, để trang vẽ bằng canvas đọc lại được."""
    return f"data:{mimetypes.guess_type(tep.name)[0]};base64," + base64.b64encode(tep.read_bytes()).decode()


def tim(tu, cum, tu_lan):
    can = [chuan(x) for x in cum.split() if chuan(x)]
    for vt in range(tu_lan, len(tu) - len(can) + 1):
        if [chuan(x[0]) for x in tu[vt:vt + len(can)]] == can:
            return vt
    return None


def du_lieu(P, W, kb, doc_lai=False):
    f, da_doc = W / "moc.json", W / "giong.id"
    if doc_lai or not f.is_file() or not da_doc.is_file() or [m["cau"] for m in json.loads(f.read_text("utf-8"))] != [x for c in kb["canh"] for x in c["loi"]] \
            or da_doc.read_text("utf-8") != giong_id(kb):
        lam_giong(P, W, kb, doc_lai); da_doc.write_text(giong_id(kb), "utf-8")
    marks = json.loads(f.read_text("utf-8"))
    dai = round(marks[-1]["end"] + float(kb.get("ket", 1.8)), 2)
    canh = []
    for ci, c in enumerate(kb["canh"]):
        ms = [m for m in marks if m["canh"] == ci]
        b = json.loads(json.dumps(c["bang"]))
        a = 0 if ci == 0 else ms[0]["start"] - .3
        doc = [x for m in ms for x in m["tu"]]
        hien = []                                     # cùng mốc, nhưng theo chữ hiện trên phụ đề
        for m in ms:
            for hi, (chu, _) in enumerate(tach(m["cau"])):
                q = [x for x in m["tu"] if x[3] == hi]
                hien += [[w, q[0][1]] for w in chu.split() if q]
        def moc(o, mac_dinh, lan):
            if "khi" not in o:
                return mac_dinh, lan
            if isinstance(o["khi"], (int, float)):
                return a + o["khi"], lan
            for tu in (doc, hien):
                for bat_dau in (lan, 0):
                    ds = [x for x in tu if x[1] > (bat_dau or -1)]
                    vt = tim(ds, o["khi"], 0)
                    if vt is not None:
                        return ds[vt][1], ds[vt][1]
            dung(f"cảnh {ci + 1}: không tìm thấy '{o['khi']}' trong lời đọc của cảnh này")
        b["t"], lan = moc(b, ms[0]["start"], 0)
        noi = b["loai"] in ("cot", "duong")
        for i, m in enumerate(b["muc"]):
            m["noi"] = noi and ("khi" in m or m.get("chi", False))
            m["t"], lan = moc(m, b["t"] + (1.2 if noi else .1 + i * .35), lan)
            m["t"] = round(m["t"], 3)
            if b["loai"] == "anh":
                t = P / m.pop("tep")
                if not t.is_file():
                    dung(f"cảnh {ci + 1}: không thấy ảnh {t}")
                b["du_lieu"] = nhung(t)
        if b.get("tep"):                              # ảnh bài báo của một tin
            b["anh"] = nhung(P / b.pop("tep"))
        canh.append({"a": round(a, 3), "buoc": c.get("buoc"), "bang": b})
        if thoi_su(kb) and ci:
            canh[-1]["cat"] = canh[-1]["a"]             # chỗ cắt hình người dẫn, lúc này ảnh đã phủ kín
            if b.get("anh") and len(ms) > 1:            # ảnh phủ kín màn hình lúc đọc tiêu đề, rồi thu về khi vào phần tóm tắt
                truoc = max(m["end"] for m in marks if m["canh"] == ci - 1)
                canh[-1] |= {"a": round(truoc + .2, 3), "thu": round(min(ms[0]["end"] - .1, ms[0]["start"] + 6), 3)}
    for x, y in zip(canh, canh[1:]):
        x["b"] = y["a"]
    canh[-1]["b"] = dai + 1

    caps = []
    for m in marks:
        dong, ra = [], []
        for hi, (chu, _) in enumerate(tach(m["cau"])):
            q = [x for x in m["tu"] if x[3] == hi]
            if not q:                                 # dấu gạch đứng riêng
                if dong: dong[-1][0] += " " + chu
                continue
            if dong and len(" ".join(x[0] for x in dong)) + len(chu) > 38:
                ra.append(dong); dong = []
            dong.append([chu, q[0][1]])
            if re.search(r"[,;:.?!…]$", chu) and len(" ".join(x[0] for x in dong)) > 14:
                ra.append(dong); dong = []
        if dong: ra.append(dong)
        if len(ra) > 1 and len(" ".join(x[0] for x in ra[-1] + ra[-2])) <= 44 and len(ra[-1]) < 3:
            duoi = ra.pop(); ra[-1] += duoi
        for i, d in enumerate(ra):
            caps.append({"w": d, "a": d[0][1], "b": ra[i + 1][0][1] if i + 1 < len(ra) else m["end"] + .25})

    v, _ = sf.read(W / "giong.wav", dtype="float32")
    n = SR // 50; e = np.sqrt(np.mean(v[:len(v) // n * n].reshape(-1, n) ** 2, 1))
    e = np.clip(e / np.percentile(e[e > .01], 92), 0, 1); e[e < .03] = 0
    D = {"dai": dai, "env": [round(float(x), 2) for x in e], "tu": [x[:3] for m in marks for x in m["tu"]],
         "cau": [{"start": m["start"], "end": m["end"]} for m in marks], "caps": caps if kb.get("hien_phu_de", True) else [], "canh": canh,
         "tieu_de": kb.get("tieu_de", ""), "phu_de": kb.get("phu_de", ""), "nhan": kb.get("nhan", "Phóng viên AI"),
         "nguoi": kb.get("nguoi", {})}
    if thoi_su(kb):
        import nguoi_that
        D |= {"mo": MO_DAU, "nen": nhung(P / kb["that"]["anh"] if kb["that"]["truong_quay"] else TRUONG_QUAY), "nhan_chay": kb.get("nhan_chay", "Tin trong tuần"), "o": nguoi_that.VUNG if kb["that"]["truong_quay"] else None, "caps": [],
              **{k: kb[k] for k in ("ten", "tuan", "ngay", "chay")}}
        shutil.copy(MC / "assets" / "thoi-su.html", W / "trang.html")
        for x in ("thoi-su.js", *(f"BeVietnamPro-{k}.ttf" for k in ("Medium", "SemiBold", "Bold"))):
            shutil.copy(MC / "assets" / x, W / x)
    else:
        for x in ("mc.js", "canh.js", "bang.js", "trang.html"):
            shutil.copy(MC / "assets" / x, W / x)
    rieng = P / "rieng.js"
    (W / "rieng.js").write_text(rieng.read_text("utf-8") if rieng.is_file() else "", "utf-8")
    (W / "du-lieu.js").write_text("const D=" + json.dumps(D, ensure_ascii=False) + ";", "utf-8")
    return D


def thoi_su(kb):
    return kb.get("kieu") == "thoi_su"


def giong_id(kb):
    return json.dumps([*([MO_DAU + LUOT] if thoi_su(kb) else []), kb.get("giong", "Mai Anh"), kb.get("cao_do", 1.09), kb.get("nghe_lai", True), [[c["loi"], c.get("nghi", .6)] for c in kb["canh"]]], ensure_ascii=False)


# ---------- hậu kỳ giọng, nhạc nền, tiếng động ----------
def loc(x, bo_loc):
    """Cho âm thanh một kênh đi qua bộ lọc của ffmpeg, giữ nguyên độ dài."""
    r = subprocess.run([FF, "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", bo_loc,
                        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=x.astype(np.float32).tobytes(), capture_output=True)
    if r.returncode:
        dung("xử lý âm thanh hỏng: " + r.stderr.decode("utf-8", "replace")[-300:])
    y = np.frombuffer(r.stdout, np.float32)
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def do_to(x):
    """Độ to cả bài, LUFS."""
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode("utf-8", "replace"))
    if not m:
        dung("không đo được độ to của âm thanh")
    return float(m[-1])


def can_to(x, lufs=-16):
    """Đưa về độ to chuẩn bằng một mức tăng cố định, để khoảng nghỉ không bị kéo to lên."""
    return loc(x * 10 ** ((lufs - do_to(x)) / 20), "alimiter=limit=0.84:level=0:latency=1")


def lam_day(v):
    """Giọng máy đọc khô và tối: làm sáng, nén nhẹ, thêm độ vang của phòng thu. Không đổi thời điểm nào, nên môi vẫn khớp."""
    v = loc(v, "highpass=f=75,equalizer=f=320:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=.9:g=2.5,highshelf=f=6500:g=5,"
               "aexciter=amount=1.5:drive=6:freq=6500:ceil=16000,deesser=i=.25,"
               "acompressor=threshold=-22dB:ratio=2.5:attack=8:release=140:makeup=1.5")
    rng = np.random.default_rng(2); n = int(.28 * SR); u = np.arange(n) / SR
    vang = rng.normal(size=n) * np.exp(-u * 26) * (u > .009)            # tiếng dội tắt trong khoảng 0,25 giây
    vang = loc(vang, "highpass=f=250,lowpass=f=6000"); vang /= np.sqrt((vang ** 2).sum())
    m = 1 << (len(v) + n).bit_length()
    uot = np.fft.irfft(np.fft.rfft(v, m) * np.fft.rfft(vang, m), m)[:len(v)]
    phong = loc(rng.normal(size=len(v)), "highpass=f=90,lowpass=f=1800")  # nền phòng rất nhỏ, để khoảng nghỉ không im bặt
    return v + .11 * uot + phong / np.sqrt((phong ** 2).mean()) * np.sqrt((v ** 2).mean()) * 10 ** (-46 / 20)


def tron_tieng(W, D, nhac=1.0):
    N = int(D["dai"] * SR); t = np.arange(N) / SR; rng = np.random.default_rng(1)
    v, _ = sf.read(W / "giong.wav", dtype="float32")
    voice = np.zeros(N); voice[:min(N, len(v))] = v[:N]; voice = lam_day(voice)
    pad, fx = np.zeros(N), np.zeros(N)
    hop = [(110, 164.8, 220, 277.2), (92.5, 138.6, 220, 277.2), (73.4, 146.8, 220, 293.7), (82.4, 164.8, 207.7, 246.9)]
    for i in range(int(D["dai"] / 7.2) + 1):
        a = i * 7.2; k = slice(int(a * SR), min(N, int((a + 9.2) * SR))); u = t[k]
        env = np.clip((u - a) / 2, 0, 1) * np.clip((a + 9.2 - u) / 2, 0, 1)
        for f in hop[i % 4]:
            pad[k] += env * (np.sin(2 * np.pi * f * u) + .35 * np.sin(2 * np.pi * f * 1.003 * u + 1)) / f ** .35
    pad /= np.abs(pad).max()

    def add(at, x, g):
        i = max(0, int(at * SR)); x = x[:max(0, N - i)]; fx[i:i + len(x)] += g * x

    def tone(f, d=.35):
        u = np.arange(int(d * SR)) / SR; return np.sin(2 * np.pi * f * u) * np.exp(-u * 14) * np.clip(u / .004, 0, 1)

    def whoosh(d=.5):
        n = int(d * SR); x = np.convolve(rng.normal(size=n), np.ones(24) / 24, "same")
        return x * np.sin(np.pi * np.arange(n) / n) ** 2 * 2
    thang = [440, 494, 554, 659, 740, 831, 880]
    for i, c in enumerate(D["canh"]):
        if i: add(c["a"] - .2, whoosh(), .15)
        for j, m in enumerate(c["bang"]["muc"]):
            if c["bang"]["loai"] in ("cot", "duong") and not m["noi"]: continue
            add(m["t"], tone(thang[j % 7]), .13)
    if "mo" in D:                                     # nhạc hiệu: to ở cảnh mở đầu, nhỏ dần khi bắt đầu nói
        for j, f in enumerate((440, 554, 659, 880)):
            add(.35 + j * .16, tone(f, .9), .3)
        add(D["mo"] - .1, whoosh(1.1), .35)
        pad *= 1 + 4 * np.clip((D["cau"][0]["start"] - t) / 1.2, 0, 1)
    nen = pad * .045 * np.clip(t / (.4 if "mo" in D else 1.5), 0, 1) * np.clip((D["dai"] - t) / 2, 0, 1)
    sf.write(W / "tieng.wav", can_to(voice / np.abs(voice).max() * .8 + (nen + fx * .6) * nhac), SR)


def nguoi_dan(P, W, D, kb, that):
    """Chuẩn bị hình người dẫn như thật. that=False: chỉ một hình đứng yên để xem bố cục."""
    shutil.rmtree(W / "nguoi", ignore_errors=True)
    if not kb.get("that"):
        return
    import gpu_tu_xa, nguoi_that
    try:
        if that:
            nguoi_that.tao(W, D, P / kb["that"]["anh"], kb["that"].get("che_do", "fast"), kb["that"]["truong_quay"])
        elif not kb["that"]["truong_quay"]:           # ảnh trường quay đã có sẵn người ngồi yên
            nguoi_that.xem_truoc(W, P / kb["that"]["anh"])
    except (gpu_tu_xa.LoiMayChu, OSError, ValueError) as e:
        dung(str(e))


def chup(W, D, luc=None):
    r = subprocess.run(["node", MC / "dung.mjs", W, MC.parent, str(D["dai"])] + ([",".join(map(str, luc))] if luc else []))
    if r.returncode:
        dung("dựng khung hình hỏng, xem thông báo ở trên")


def main():
    doc_lai = "--doc-lai" in sys.argv
    if doc_lai: sys.argv.remove("--doc-lai")
    if len(sys.argv) < 3 or sys.argv[2] not in ("giong", "xem", "video"):
        sys.exit(__doc__)
    P = Path(sys.argv[1]).resolve(); W = P / "lam-viec"; W.mkdir(exist_ok=True)
    kb = tai_kich_ban(P); D = du_lieu(P, W, kb, doc_lai)
    if sys.argv[2] == "giong":
        print(f"Tổng {D['dai']} giây.")
        for i, c in enumerate(D["canh"], 1):
            print(f"  cảnh {i} [{c['bang']['loai']}] {c['a']:.1f}s:", ", ".join(f"{m['t']:.2f}{'*' if m.get('chi') else ''}" for m in c["bang"]["muc"]))
    elif sys.argv[2] == "xem":
        if len(sys.argv) > 3:
            luc = [float(x) for x in sys.argv[3].split(",")]
        else:                                         # mỗi mục được chỉ một ảnh, và một ảnh lúc cảnh đã hiện đủ
            luc = sorted({round(min(m["t"] + .7, D["dai"] - .1), 2) for c in D["canh"] for m in c["bang"]["muc"] if m.get("chi")}
                         | {round(min(c["b"], D["dai"]) - .5, 2) for c in D["canh"]} | {round(c["thu"] - .2, 2) for c in D["canh"] if "thu" in c} | ({MO_DAU - .5} if thoi_su(kb) else set()))
            if len(luc) > 24:
                luc = [luc[round(i * (len(luc) - 1) / 23)] for i in range(24)]
        nguoi_dan(P, W, D, kb, False); chup(W, D, luc)
        cot = 1 if len(luc) == 1 else 2 if len(luc) <= 4 else 3 if len(luc) <= 9 else 4
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", W / "xem/%05d.jpg", "-vf",
                        f"scale={1920 if cot == 1 else 2560 // cot // 2 * 2}:-2:flags=lanczos,tile={cot}x{-(-len(luc) // cot)}", "-frames:v", "1", P / "xem.png"], check=True)
        print("Xem:", P / "xem.png", "| trái sang phải, trên xuống:", luc)
    else:
        can = D["dai"] * 25 * .6e6                     # mỗi khung hình khoảng 0,3-0,5 MB, xóa sau khi ghép xong
        if shutil.disk_usage(W).free < can + 1e9:
            dung(f"ổ đĩa cần trống khoảng {can / 1e9 + 1:.0f} GB để dựng video này")
        tron_tieng(W, D, float(kb.get("nhac", 1))); nguoi_dan(P, W, D, kb, True)
        print("  vẽ khung hình...", flush=True); chup(W, D); ra, tam = P / (P.name + ".mp4"), W / "ghep.mp4"
        print("  ghép hình và tiếng...", flush=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "25", "-i", W / "khung/%05d.jpg", "-i", W / "tieng.wav",
                        "-vf", f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fade=out:st={D['dai'] - .5:.2f}:d=0.5",
                        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k",
                        "-t", str(D["dai"]), "-metadata", "comment=AI-generated content / Noi dung tao boi AI", "-movflags", "+faststart", tam], check=True)
        tam.replace(ra)
        shutil.rmtree(W / "khung"); shutil.rmtree(W / "nguoi", ignore_errors=True)
        print("Xong:", ra, f"({D['dai']} giây)")


if __name__ == "__main__":
    main()
