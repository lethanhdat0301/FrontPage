"""Chạy trên server GPU khi máy tạo video không SSH vào được: lấy việc từ GitHub, tạo hình, đẩy kết quả lên lại.

  python3 video/gpu/nhan_viec.py --gpu 3 2 --chung        làm các việc đang có rồi thoát
  python3 video/gpu/nhan_viec.py --gpu 3 2 --chung --cho  làm xong thì chờ việc mới, Ctrl+C để dừng
  python3 video/gpu/nhan_viec.py --kiem-tra               chỉ xem GPU, RAM, đĩa và quyền đẩy lên GitHub

Chỉ cần git, python3 và bash. Dừng giữa chừng thì chạy lại lệnh cũ, các đoạn đã xong được giữ.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import kho_git
from kho_git import VIEC, XONG, LoiGit

HERE = Path(__file__).resolve().parent
NGHI = 30       # giây giữa hai lần hỏi GitHub


def con_viec(remote, ma):
    try:
        return VIEC + ma in kho_git.cac_nhanh(remote)
    except LoiGit:      # mất mạng một lúc thì cứ làm tiếp
        return True


def chay(goc, ma, remote):
    """Chạy chay.sh. Trả về mã lỗi, hoặc None nếu máy tạo video đã bấm Dừng (nhánh việc bị xóa)."""
    p = subprocess.Popen(["bash", str(goc / "code" / "chay.sh"), str(goc / "viec" / ma)], start_new_session=True,
                         stdin=subprocess.DEVNULL)
    try:
        while True:
            try:
                return p.wait(NGHI)
            except subprocess.TimeoutExpired:
                if not con_viec(remote, ma):
                    return None
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)    # trả GPU
            p.wait()


def lam(goc, ma, a):
    thu_muc = goc / "viec" / ma
    thu_muc.mkdir(parents=True, exist_ok=True)
    kho_git.nhan(a.kho, VIEC + ma, thu_muc)
    viec = json.loads((thu_muc / "viec.json").read_text("utf-8"))
    if not all(re.fullmatch(r"doan-\d{3}", ten) for ten, _ in viec["doan"]):
        raise LoiGit(f"việc {ma} có tên đoạn không hợp lệ")
    viec.update(gpus=a.so_gpu or len(a.gpu) or viec["gpus"], allowed=a.gpu, share=a.chung, models=a.models)
    (thu_muc / "viec.json").write_text(json.dumps(viec), "utf-8")
    shutil.copytree(HERE, goc / "code", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    print(f"Việc {ma}: {len(viec['doan'])} đoạn, {sum(n for _, n in viec['doan']) / 25:.0f} giây video", flush=True)
    loi = chay(goc, ma, a.kho)
    if loi is None:
        print(f"Việc {ma} đã được dừng từ máy tạo video.", flush=True)
    elif loi:       # nhật ký chỉ ở trên server, vì repo có thể công khai
        kho_git.gui(a.kho, XONG + ma, [("loi.txt", str(loi).encode())], [VIEC + ma])
        print(f"Việc {ma} KHÔNG thành công (mã {loi}), xem các dòng phía trên.", flush=True)
        return False
    else:
        print("Đẩy kết quả lên GitHub...", flush=True)
        kho_git.gui(a.kho, XONG + ma, [(f"{ten}.mkv", thu_muc / f"{ten}.mkv") for ten, _ in viec["doan"]], [VIEC + ma])
        print(f"Việc {ma} xong.", flush=True)
    shutil.rmtree(thu_muc)      # không để ảnh và giọng nằm lại trên server
    return True


def kiem_quyen(remote):
    """Thử quyền đẩy trước, để không chạy GPU hàng giờ rồi mới biết không gửi về được."""
    try:
        kho_git.git("push", "--quiet", "--dry-run", remote, f"HEAD:refs/heads/{XONG}thu")
    except LoiGit as error:
        sys.exit(f"LỖI: server này chưa đẩy được lên GitHub.\n{error}\n"
                 "Cách sửa: chạy `git config credential.helper 'cache --timeout=86400'` rồi `git push --dry-run` "
                 "và đăng nhập một lần; git sẽ nhớ trong 24 giờ.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gpu", type=int, nargs="+", default=[], help="chỉ dùng các GPU này; bỏ trống là mọi GPU trống")
    p.add_argument("--so-gpu", type=int, default=0, help="số GPU tối đa chạy cùng lúc")
    p.add_argument("--chung", action="store_true", help="chạy chung GPU đang bận nếu còn trống từ 45 GB VRAM")
    p.add_argument("--cho", action="store_true", help="làm xong thì chờ việc mới")
    p.add_argument("--kiem-tra", action="store_true", help="chỉ xem, không cài và không chạy gì")
    p.add_argument("--dir", default="~/tech-pulse-video", help="nơi để môi trường và model, cần khoảng 120 GB")
    p.add_argument("--models", default="", help="thư mục model có sẵn, khỏi tải lại")
    p.add_argument("--kho", default="origin", help="remote git để trao đổi")
    a = p.parse_args()
    goc = Path(a.dir).expanduser().resolve()
    if a.kiem_tra:
        subprocess.run("nvidia-smi --query-gpu=index,name,memory.total,memory.used,utilization.gpu --format=csv; "
                       "echo; free -g | head -2; echo; df -h ~", shell=True)
        kiem_quyen(a.kho)
        print("\nĐẩy lên GitHub: được")
        return
    kiem_quyen(a.kho)
    goc.mkdir(parents=True, exist_ok=True)
    import fcntl
    khoa = open(goc / "nhan-viec.lock", "w")
    try:
        fcntl.flock(khoa, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("LỖI: đã có một nhan_viec.py đang chạy trên server này.")
    tot, bao = True, False
    while True:
        try:
            ds = sorted(n[len(VIEC):] for n in kho_git.cac_nhanh(a.kho) if re.fullmatch(VIEC + "[0-9a-f]{16}", n))
            for ma in ds:
                tot = lam(goc, ma, a) and tot
                bao = False
        except LoiGit as error:
            if not a.cho:
                sys.exit(f"LỖI: {error}")
            print(f"GitHub: {error}. Sẽ thử lại.", flush=True)
            ds = []
        if not a.cho:
            if not ds:
                print("Không có việc nào trên GitHub. Bấm Dựng video ở máy tạo video trước.")
            sys.exit(0 if tot else 1)
        if not bao:
            print("Đang chờ việc mới từ GitHub, Ctrl+C để dừng...", flush=True)
            bao = True
        time.sleep(NGHI)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Đã dừng."))
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nĐã dừng. Chạy lại lệnh cũ để làm tiếp.")
