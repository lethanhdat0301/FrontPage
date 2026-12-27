"""Gửi việc lên server GPU, theo dõi và lấy video về. Cấu hình ở video/.env (mẫu: .env.example).

Hai cách nối: SSH (GPU_HOST), hoặc qua GitHub khi không SSH được (GPU_GIT, server chạy video/gpu/nhan_viec.py).

  python gpu_tu_xa.py kiem-tra             xem GPU, đĩa và RAM trống của server, không cài gì
  python gpu_tu_xa.py dung <mã việc>       dừng một việc đang chạy trên server

Việc chạy tách khỏi kết nối: mất mạng hay tắt máy này thì server vẫn làm, chạy lại sẽ theo dõi tiếp.
"""
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
CODE = VIDEO / "gpu"
sys.path.append(str(CODE))
import kho_git
from kho_git import VIEC, XONG, LoiGit

RETRIES = 40              # số lần thử lại khi mất mạng
NGHI = 20                 # giây giữa hai lần hỏi GitHub
LAN_TAI = 6               # số lần thử tải kết quả từ GitHub


class LoiMayChu(Exception):
    pass


def cau_hinh():
    """Đọc các dòng GPU_ trong video/.env; biến môi trường cùng tên được ưu tiên."""
    values, path = {}, VIDEO / ".env"
    for line in path.read_text("utf-8-sig").splitlines() if path.is_file() else ():
        key, equals, value = line.partition("=")
        if equals and not line.lstrip().startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    get = lambda key, default="": os.environ.get(key) or values.get(key) or default
    c = {"host": get("GPU_HOST"), "dir": get("GPU_DIR", "~/tech-pulse-video").rstrip("/"), "models": get("GPU_MODELS_DIR"),
         "share": get("GPU_SHARE", "0") == "1", "git": get("GPU_GIT"),
         "ssh": shlex.split(get("GPU_SSH", "ssh"), posix=os.name != "nt")}
    if c["git"].startswith("-"):
        raise LoiMayChu("GPU_GIT phải là tên remote (origin) hoặc địa chỉ repo")
    if not c["host"] and not c["git"]:
        raise LoiMayChu("chưa có GPU_GIT hoặc GPU_HOST trong video/.env")
    if not c["git"] and not re.fullmatch(r"[\w.][\w.@-]*", c["host"]):
        raise LoiMayChu("GPU_HOST phải là tên trong ~/.ssh/config hoặc dạng tai-khoan@dia-chi")
    for name in ("dir", "models"):
        if (c[name] or name == "dir") and not re.fullmatch(r"(~|/)[\w./-]*[\w-]", c[name]):
            raise LoiMayChu(f"đường dẫn trên server không hợp lệ: {c[name] or '/'}")
    try:
        c["gpus"] = max(1, min(int(get("GPU_COUNT", "4")), 8))
        c["allowed"] = [int(x) for x in get("GPU_ALLOWED").replace(",", " ").split()]
    except ValueError:
        raise LoiMayChu("GPU_COUNT và GPU_ALLOWED phải là số") from None
    return c


def lenh(c, command, **options):
    args = [*c["ssh"], "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=15", c["host"], command]
    return subprocess.run(args, capture_output=True, **options)


def goi(c, command, data=None):
    r = lenh(c, command, input=data)
    if r.returncode:
        loi = r.stderr.decode("utf-8", "replace").strip()[-400:]
        if "Permission denied" in loi:
            loi += "\nMáy này phải đăng nhập được bằng khóa SSH, không hỏi mật khẩu."
        raise LoiMayChu(f"server {c['host']}: {loi or f'lệnh dừng với mã {r.returncode}'}")
    return r.stdout


def _goi_tar(files):
    """files: [(tên trên server, bytes)] -> một gói tar.gz."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name, content in files:
            info = tarfile.TarInfo(name)
            info.size, info.mtime = len(content), int(time.time())
            tar.addfile(info, io.BytesIO(content))
    return data.getvalue()


def _ma_nguon():
    for path in sorted(CODE.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            content = path.read_bytes()
            yield "code/" + path.relative_to(CODE).as_posix(), content.replace(b"\r\n", b"\n")


def _theo_doi(c, viec):
    """In nhật ký của việc tới khi xong. Trả về mã lỗi. Mất kết nối thì nối lại từ dòng đang đọc dở."""
    line, tries = 1, 0
    while True:
        command = (f"cd {viec} && tail -n +{line} -f --pid=$(cat pid) nhat-ky; echo; "
                   "sleep 1; if [ -f ma-loi ]; then echo @@$(cat ma-loi); else echo @@137; fi")
        args = [*c["ssh"], "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=15", c["host"], command]
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        for raw in process.stdout:
            text = raw.decode("utf-8", "replace").rstrip()
            if text.startswith("@@") and text[2:].isdigit():
                process.wait()
                return int(text[2:])
            line, tries = line + 1, 0
            text = text.split("\r")[-1].strip()
            if text and "it/s]" not in text and "s/it]" not in text and "%|" not in text:
                print("  [server]", text, flush=True)
        process.wait()
        tries += 1
        if tries > RETRIES:
            raise LoiMayChu("mất kết nối quá lâu. Việc vẫn chạy trên server; bấm dựng lại để theo dõi tiếp.")
        print("  Mất kết nối, đang nối lại...", flush=True)
        time.sleep(15)


def _chay_git(c, ma, photo, doan, options, ra):
    """Gửi việc lên GitHub rồi chờ server trả kết quả. Tắt giữa chừng thì dựng lại sẽ chờ tiếp."""
    remote, viec, xong = c["git"], VIEC + ma, XONG + ma
    can, moi, loi_mang = {f"{name}.mkv" for name, _, _ in doan}, True, 0
    try:
        co = kho_git.cac_nhanh(remote)
        while True:
            if xong in co:
                print("  lấy kết quả từ GitHub...", flush=True)
                for lan in range(LAN_TAI):
                    try:
                        file = kho_git.nhan(remote, xong, ra)
                        break
                    except LoiGit as error:       # file nặng hàng trăm MB, GitHub hay ngắt giữa chừng
                        if lan == LAN_TAI - 1:
                            raise
                        print(f"  Tải bị ngắt ({str(error).splitlines()[0][:120]}), đang tải lại...", flush=True)
                        time.sleep(NGHI)
                if can <= file:
                    kho_git.xoa(remote, xong, viec)
                    return
                (ra / "loi.txt").unlink(missing_ok=True)
                if not moi:
                    kho_git.xoa(remote, xong)
                    raise LoiMayChu("tạo hình trên server không thành công, xem lỗi ở cửa sổ đang chạy nhan_viec.py trên server")
            if moi and (viec not in co or xong in co):      # chưa gửi, hoặc lần trước hỏng: gửi lại
                job = {**options, "gpus": c["gpus"], "doan": [[name, frames] for name, _, frames in doan]}
                print(f"  đẩy việc lên GitHub (nhánh {viec})...", flush=True)
                kho_git.gui(remote, viec, [("viec.json", json.dumps(job).encode()), ("anh.jpg", photo),
                                           *((f"{name}.wav", wav) for name, wav, _ in doan)], [xong])
            elif viec not in co:
                raise LoiMayChu("việc này đã bị gỡ khỏi GitHub, bấm dựng lại để gửi lại")
            if moi:
                print("  Đã gửi. Trên server, trong thư mục dự án, chạy: git pull && python3 video/gpu/nhan_viec.py --gpu "
                      f"{' '.join(map(str, c['allowed'])) or '<số GPU>'}{' --chung' if c['share'] else ''}", flush=True)
                print("  Đang chờ server làm xong và đẩy kết quả lên...", flush=True)
                moi = False
            while True:
                time.sleep(NGHI)
                try:
                    co, loi_mang = kho_git.cac_nhanh(remote), 0
                    break
                except LoiGit:
                    loi_mang += 1
                    if loi_mang > RETRIES:
                        raise
    except LoiGit as error:
        raise LoiMayChu(f"GitHub: {error}") from None


def chay(ma, photo, doan, options, ra):
    """doan: [(tên, bytes WAV, số khung)]. Tạo hình trên server rồi lưu <tên>.mkv vào thư mục `ra`."""
    c = cau_hinh()
    if c["git"]:
        return _chay_git(c, ma, photo, doan, options, ra)
    viec = f"{c['dir']}/viec/{ma}"
    song = f"[ -f {viec}/pid ] && kill -0 $(cat {viec}/pid) 2>/dev/null && [ ! -f {viec}/ma-loi ]"
    print(f"  kết nối server {c['host']}...", flush=True)
    if goi(c, f"if {song}; then echo co; fi").strip() == b"co":
        print("  việc này đang chạy trên server, theo dõi tiếp", flush=True)
    else:
        job = {**options, "gpus": c["gpus"], "allowed": c["allowed"], "share": c["share"], "models": c["models"],
               "doan": [[name, frames] for name, _, frames in doan]}
        files = [*_ma_nguon(), (f"viec/{ma}/viec.json", json.dumps(job).encode()), (f"viec/{ma}/anh.jpg", photo),
                 *((f"viec/{ma}/{name}.wav", wav) for name, wav, _ in doan)]
        goi(c, f"mkdir -p {c['dir']} && tar -xzf - -C {c['dir']}", _goi_tar(files))
        goi(c, f"cd {c['dir']} && rm -f viec/{ma}/pid viec/{ma}/ma-loi && : > viec/{ma}/nhat-ky && "
               f"(setsid bash -c 'echo $$ > viec/{ma}/pid; exec bash code/chay.sh viec/{ma}' > viec/{ma}/nhat-ky 2>&1 < /dev/null &) ; "
               f"for i in 1 2 3 4 5 6 7 8 9 10; do [ -s viec/{ma}/pid ] && exit 0; sleep 1; done; exit 1")
    code = _theo_doi(c, viec)
    if code:
        raise LoiMayChu(f"tạo hình trên server không thành công (mã {code}), xem các dòng [server] phía trên")
    for name, _, _ in doan:
        tam = ra / f"{name}.tam"
        tam.write_bytes(goi(c, f"cat {viec}/{name}.mkv"))
        tam.replace(ra / f"{name}.mkv")
    goi(c, f"rm -rf {viec}")   # đã lấy về; không để ảnh và giọng nằm lại trên server


def dung_viec(ma):
    c = cau_hinh()
    if c["git"]:        # server thấy nhánh việc mất thì tự dừng
        try:
            return kho_git.xoa(c["git"], VIEC + ma, XONG + ma)
        except LoiGit as error:
            raise LoiMayChu(f"GitHub: {error}") from None
    goi(c, f"cd {c['dir']}/viec/{ma} 2>/dev/null && [ -s pid ] && kill -TERM -- -$(cat pid) 2>/dev/null; true")


def kiem_tra():
    c = cau_hinh()
    if c["git"]:
        sys.exit("Đang nối qua GitHub. Chạy trên server: python3 video/gpu/nhan_viec.py --kiem-tra")
    print(goi(c, "nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu --format=csv; echo; free -g | head -2; echo; "
                 f"df -h ~; echo; ls -d {c['dir']} {c['models']} 2>/dev/null; true").decode("utf-8", "replace"))


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["kiem-tra"]:
            kiem_tra()
        elif len(sys.argv) == 3 and sys.argv[1] == "dung" and re.fullmatch(r"[0-9a-f]+", sys.argv[2]):
            dung_viec(sys.argv[2])
        else:
            sys.exit(__doc__)
    except LoiMayChu as error:
        sys.exit(f"LỖI: {error}")
