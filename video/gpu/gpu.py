"""Cấp phát GPU: chỉ lấy GPU trống; khi được phép (GPU_SHARE=1) thì dùng cả phần VRAM còn dư của GPU đang bận."""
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
RESERVE_GB = 5       # chạy chung: luôn chừa lại cho việc đang có trên GPU
SHARE_MIN_GB = 40    # chạy chung: cần ít nhất chừng này cho InfiniteTalk 720p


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


def shared_gpus(allowed=()):
    """GPU đang có việc khác nhưng còn đủ VRAM: [(số thứ tự, uuid, số GB được dùng)], nhiều chỗ nhất đứng đầu."""
    errors, found = ecc_errors(), []
    for index, uuid, total, used in _smi("--query-gpu=index,uuid,memory.total,memory.used"):
        if (allowed and int(index) not in allowed) or not (total.isdigit() and used.isdigit()) or errors.get(uuid):
            continue
        budget = (int(total) - int(used)) / 1024 - RESERVE_GB
        if budget >= SHARE_MIN_GB:
            found.append((int(index), uuid, int(budget)))
    return sorted(found, key=lambda g: -g[2])


def candidates(allowed=(), share=False):
    """GPU dùng được lúc này: (số thứ tự, uuid, trần VRAM). Trần None là GPU trống, được dùng hết."""
    free = [(index, uuid, None) for index, uuid in free_gpus(allowed)]
    taken = {uuid for _, uuid, _ in free}
    return free + [g for g in shared_gpus(allowed) if g[1] not in taken] if share else free


@contextlib.contextmanager
def acquire(want, allowed=(), share=False, poll_seconds=30):
    """Giữ từ 1 đến `want` GPU; chưa có GPU nào thì chờ. Tự trả lại khi xong."""
    held = []
    try:
        waiting = False
        while not held:
            for index, uuid, _ in candidates(allowed, share):
                if len(held) == want:
                    break
                lock = _try_lock(uuid)
                if lock is None:
                    continue
                # Kiểm tra lại sau khi khóa: người khác có thể vừa chiếm GPU này.
                now = next((g for g in candidates(allowed, share) if g[1] == uuid), None)
                if now:
                    held.append((*now, lock))
                else:
                    lock.close()
            if not held:
                if not waiting:
                    print("Chưa có GPU đủ chỗ, đang xếp hàng chờ...", flush=True)
                    waiting = True
                time.sleep(poll_seconds)
        errors = ecc_errors()
        for index, uuid, budget, _ in held:
            if budget:
                print(f"GPU {index} đang có việc khác, chạy chung và dùng tối đa {budget} GB VRAM", flush=True)
            if errors.get(uuid):
                print(f"CẢNH BÁO: GPU {index} đang báo {errors[uuid]} lỗi ECC không sửa được, việc có thể "
                      "bị ngắt giữa chừng. Nên báo quản trị server kiểm tra GPU này.", flush=True)
        yield [(index, uuid, budget) for index, uuid, budget, _ in held]
    finally:
        for *_, lock in held:
            lock.close()


if __name__ == "__main__":
    bad = ecc_errors()
    print("GPU đang trống:", ", ".join(
        f"{i} (có {bad[u]} lỗi ECC)" if bad.get(u) else str(i) for i, u in free_gpus()) or "không có")
    sys.exit(0)
