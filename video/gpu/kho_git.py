"""Chuyển file qua GitHub bằng nhánh tạm. Dùng ở cả hai máy, không đụng tới thư mục đang làm việc hay các nhánh khác.

  gpu-viec-<mã>   máy tạo video gửi lên: viec.json, anh.jpg, doan-*.wav
  gpu-xong-<mã>   server GPU trả về: doan-*.mkv, hoặc loi.txt

Mỗi nhánh chỉ có một commit rời, lấy xong thì xóa, nên lịch sử của dự án không phình ra.
"""
import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VIEC, XONG = "gpu-viec-", "gpu-xong-"
PHAN = 40 * 2**20      # GitHub không nhận file trên 100 MB nên cắt nhỏ
TEN = re.compile(r"(viec\.json|anh\.jpg|loi\.txt|doan-\d{3}\.(?:wav|mkv))\.(\d{3})")
AI = {f"GIT_{vai}_{k}": v for vai in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "Tech Pulse"), ("EMAIL", "tech-pulse@localhost"))}


class LoiGit(Exception):
    pass


def git(*args, data=None):
    r = subprocess.run(["git", "-C", str(REPO), *args], input=data, capture_output=True,
                       env={**os.environ, **AI, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode:
        raise LoiGit(r.stderr.decode("utf-8", "replace").strip()[-400:] or f"git {args[0]} dừng với mã {r.returncode}")
    return r.stdout


def cac_nhanh(remote):
    """Tên các nhánh tạm đang có trên GitHub."""
    dong = git("ls-remote", remote, f"refs/heads/{VIEC}*", f"refs/heads/{XONG}*").decode().splitlines()
    return {d.split("refs/heads/", 1)[1] for d in dong}


def gui(remote, nhanh, files, xoa=()):
    """files: [(tên, bytes hoặc Path)]. Đưa lên `nhanh` và xóa các nhánh `xoa` trong cùng một lần đẩy."""
    cay = []
    for ten, nguon in files:
        noi_dung = nguon.read_bytes() if isinstance(nguon, Path) else nguon
        for i in range(0, max(len(noi_dung), 1), PHAN):
            ma = git("hash-object", "-w", "--stdin", data=noi_dung[i:i + PHAN]).decode().strip()
            cay.append(f"100644 blob {ma}\t{ten}.{i // PHAN:03d}\n")
    commit = git("commit-tree", git("mktree", data="".join(cay).encode()).decode().strip(), "-m", nhanh).decode().strip()
    co = cac_nhanh(remote)
    git("push", "--quiet", "--atomic", remote, f"+{commit}:refs/heads/{nhanh}", *(f":refs/heads/{x}" for x in xoa if x in co))


def nhan(remote, nhanh, thu_muc):
    """Lấy các file của `nhanh` về `thu_muc`. Trả về tên các file."""
    ref = f"refs/gpu/{nhanh}"
    git("fetch", "--quiet", "--no-tags", remote, f"+refs/heads/{nhanh}:{ref}")
    try:
        file = {}
        for dong in git("ls-tree", ref).decode().splitlines():
            thong_tin, ten = dong.split("\t", 1)
            khop = TEN.fullmatch(ten)
            if not khop or thong_tin.split()[1] != "blob":
                raise LoiGit(f"nhánh {nhanh} có file lạ: {ten}")
            file.setdefault(khop[1], []).append((khop[2], thong_tin.split()[2]))
        for ten, phan in file.items():
            tam = thu_muc / f"{ten}.tam"
            with tam.open("wb") as ra:
                for _, ma in sorted(phan):
                    ra.write(git("cat-file", "blob", ma))
            tam.replace(thu_muc / ten)
        return set(file)
    finally:
        git("update-ref", "-d", ref)


def xoa(remote, *nhanh):
    co = cac_nhanh(remote).intersection(nhanh)
    if co:
        git("push", "--quiet", remote, *(f":refs/heads/{x}" for x in sorted(co)))
