"""Chạy trên server GPU: mỗi đoạn giọng đọc -> một video người nói, tạo bằng InfiniteTalk.

  python viec.py <thư mục việc>     thư mục có viec.json, anh.jpg và doan-*.wav; kết quả là doan-*.mkv

Đoạn nào có video rồi thì bỏ qua, nên chạy lại là làm tiếp.
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import gpu
import setup_models

HERE = Path(__file__).resolve().parent
LORA = "lightx2v/loras/Wan21_I2V_14B_lightx2v_cfg_step_distill_lora_rank64.safetensors"

RAM_GB = 120   # RAM trống cho mỗi GPU lúc nạp model (ước tính)


def fit_ram(want, meminfo):
    """Số GPU chạy cùng lúc mà không làm server hết RAM, ít nhất một."""
    free = next(int(line.split()[1]) for line in meminfo.splitlines() if line.startswith("MemAvailable:")) / 2**20
    return max(1, min(want, int(free // RAM_GB)))


def die_with_parent():
    """Worker tự tắt nếu tiến trình chính chết, để không giữ GPU vô ích."""
    import ctypes
    ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)


def share_out(segments, count):
    """Chia đoạn cho các GPU sao cho tổng thời lượng gần bằng nhau."""
    queues = [[] for _ in range(count)]
    for segment in sorted(segments, key=lambda s: -s["frames"]):
        min(queues, key=lambda q: sum(s["frames"] for s in q)).append(segment)
    return queues


def run_workers(cards, queues, job, folder):
    workers = []
    try:
        for (index, uuid, budget), queue in zip(cards, queues):
            path = folder / f"worker-{index}.json"
            path.write_text(json.dumps({**job, "gpu_index": index, "budget_gb": budget, "segments": queue, "lora": LORA}), "utf-8")
            workers.append(subprocess.Popen([sys.executable, str(HERE / "worker.py"), str(path)],
                                            env={**os.environ, "CUDA_VISIBLE_DEVICES": uuid},   # chỉ thấy đúng GPU được cấp
                                            preexec_fn=die_with_parent))
        while any(w.poll() is None for w in workers) and not any(w.poll() for w in workers):
            time.sleep(1)   # một worker lỗi thì dừng cả nhóm để trả GPU
    finally:
        for w in workers:
            if w.poll() is None:
                w.terminate()
        for w in workers:
            try:
                w.wait(timeout=30)
            except subprocess.TimeoutExpired:
                w.kill()
                w.wait()


def main():
    folder = Path(sys.argv[1]).resolve()
    job = json.loads((folder / "viec.json").read_text("utf-8"))
    root = HERE.parent
    job["models"] = str(Path(job["models"]).expanduser() if job["models"] else root / "models")
    job["infinitetalk"] = str(root / "third_party" / "InfiniteTalk")
    job["photo"] = str(folder / "anh.jpg")
    segments = [{"number": i, "frames": frames, "wav": str(folder / f"{name}.wav"), "video": str(folder / f"{name}.mkv")}
                for i, (name, frames) in enumerate(job.pop("doan"), 1) if not (folder / f"{name}.mkv").is_file()]
    if not segments:
        return
    setup_models.fetch_source(Path(job["infinitetalk"]))
    setup_models.fetch_models(Path(job["models"]))
    asked = min(job.pop("gpus"), len(segments))
    want = fit_ram(asked, Path("/proc/meminfo").read_text())
    if want < asked:
        print(f"RAM trống chỉ đủ cho {want} GPU chạy cùng lúc", flush=True)
    with gpu.acquire(want, job.pop("allowed"), job.pop("share")) as cards:
        print(f"Dùng GPU {', '.join(str(index) for index, *_ in cards)} cho {len(segments)} đoạn", flush=True)
        run_workers(cards, share_out(segments, len(cards)), job, folder)
    missing = [s["number"] for s in segments if not Path(s["video"]).is_file()]
    if missing:
        sys.exit(f"LỖI: chưa tạo được đoạn {missing}, xem các dòng phía trên. Chạy lại để làm tiếp.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Đã dừng."))
    main()
