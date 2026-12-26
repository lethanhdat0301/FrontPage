"""Cấp phát GPU: chỉ lấy đúng số GPU trống cần dùng, không đụng GPU người khác."""
import contextlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows, chỉ để chạy thử
    fcntl = None

FREE_MEMORY_MB = 1000
FREE_UTIL_PERCENT = 10


def _smi(*args):
    out = subprocess.run(["nvidia-smi", *args, "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, check=True, timeout=60).stdout
    return [[c.strip() for c in line.split(",")] for line in out.splitlines() if line.strip()]


def free_gpus(allowed=()):
    """Danh sách (số thứ tự, uuid) của GPU không có tiến trình nào và gần như không tốn VRAM.

    GPU đang báo lỗi bộ nhớ (ECC) được xếp cuối, chỉ dùng khi không còn GPU nào khác.
    """
    busy = {row[0] for row in _smi("--query-compute-apps=gpu_uuid,pid")}
    errors = ecc_errors()
    free = []
    for index, uuid, used, util in _smi("--query-gpu=index,uuid,memory.used,utilization.gpu"):
        if allowed and int(index) not in allowed:
            continue
        # Không đọc được số liệu thì coi như đang bận cho an toàn.
        used_mb = int(used) if used.isdigit() else FREE_MEMORY_MB
        percent = int(util) if util.isdigit() else FREE_UTIL_PERCENT
        if uuid not in busy and used_mb < FREE_MEMORY_MB and percent < FREE_UTIL_PERCENT:
            free.append((int(index), uuid))
    return sorted(free, key=lambda g: (errors.get(g[1], 0) > 0, g[0]))


def ecc_errors():
    """{uuid: số lỗi ECC không sửa được kể từ lần nạp driver gần nhất}"""
    rows = _smi("--query-gpu=uuid,ecc.errors.uncorrected.volatile.total")
    return {uuid: int(count) if count.isdigit() else 0 for uuid, count in rows}


def _lock_dir():
    uid = os.getuid() if hasattr(os, "getuid") else "win"
    path = Path(tempfile.gettempdir()) / f"video-module-gpu-{uid}"
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def _try_lock(uuid):
    handle = open(_lock_dir() / f"{uuid}.lock", "w")
    if fcntl:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return None
    return handle


@contextlib.contextmanager
def acquire(want, allowed=(), poll_seconds=30):
    """Giữ từ 1 đến `want` GPU trống; chưa có GPU nào thì chờ. Tự trả lại khi xong."""
    held = []
    try:
        waiting = False
        while not held:
            for index, uuid in free_gpus(allowed):
                if len(held) == want:
                    break
                lock = _try_lock(uuid)
                if lock is None:
                    continue
                # Kiểm tra lại sau khi khóa: người khác có thể vừa chiếm GPU này.
                if (index, uuid) in free_gpus(allowed):
                    held.append((index, uuid, lock))
                else:
                    lock.close()
            if not held:
                if not waiting:
                    print("Chưa có GPU trống, đang xếp hàng chờ...", flush=True)
                    waiting = True
                time.sleep(poll_seconds)
        errors = ecc_errors()
        for index, uuid, _ in held:
            if errors.get(uuid):
                print(f"CẢNH BÁO: GPU {index} đang báo {errors[uuid]} lỗi ECC không sửa được, việc có thể "
                      "bị ngắt giữa chừng. Nên báo quản trị server kiểm tra GPU này.", flush=True)
        yield [(index, uuid) for index, uuid, _ in held]
    finally:
        for _, _, lock in held:
            lock.close()


if __name__ == "__main__":
    bad = ecc_errors()
    print("GPU đang trống:", ", ".join(
        f"{i} (có {bad[u]} lỗi ECC)" if bad.get(u) else str(i) for i, u in free_gpus()) or "không có")
    sys.exit(0)
