"""Tải mã nguồn InfiniteTalk và các model ở phiên bản cố định. Chạy lại sẽ tải tiếp phần thiếu."""
import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

from huggingface_hub import snapshot_download

COMMIT = "50aa0a94184315407a991ae804d9b58d6d311ba8"
MODELS = [  # (kho, phiên bản, thư mục, file cần tải, dung lượng GB)
    ("Wan-AI/Wan2.1-I2V-14B-480P", "6b73f84e66371cdfe870c72acd6826e1d61cf279", "Wan2.1-I2V-14B-480P",
     ["config.json", "*.safetensors", "*.safetensors.index.json", "*.pth", "google/*",
      "xlm-roberta-large/*"], 83),
    ("MeiGen-AI/InfiniteTalk", "d59847ebdacf19245bfca3fb23311c0cada8378a", "InfiniteTalk",
     ["single/infinitetalk.safetensors"], 10),
    ("TencentGameMate/chinese-wav2vec2-base", "3991242c806928916fff4a8c0e4f76acf661b743",
     "chinese-wav2vec2-base", ["config.json", "preprocessor_config.json", "pytorch_model.bin"], 1),
    ("lightx2v/Wan2.1-I2V-14B-480P-StepDistill-CfgDistill-Lightx2v",
     "9bedb7ceaf40d43b47d892382612ff157ca15c52", "lightx2v", ["loras/*rank64.safetensors"], 1),
]


def fetch_source(target):
    marker = target / ".commit"
    if marker.exists() and marker.read_text() == COMMIT:
        return
    print("Tải mã nguồn InfiniteTalk...", flush=True)
    url = f"https://codeload.github.com/MeiGen-AI/InfiniteTalk/tar.gz/{COMMIT}"
    with urllib.request.urlopen(url, timeout=120) as response:
        archive = tarfile.open(fileobj=io.BytesIO(response.read()))
    unpacked = target.with_name(target.name + ".tmp")
    shutil.rmtree(unpacked, ignore_errors=True)
    unpacked.mkdir(parents=True)
    root = unpacked.resolve()
    for member in archive.getmembers():
        member.name = member.name.partition("/")[2]  # bỏ thư mục gốc InfiniteTalk-<commit>/
        inside = (root / member.name).resolve().is_relative_to(root)
        if member.name and inside and (member.isfile() or member.isdir()):
            archive.extract(member, unpacked)
    (unpacked / ".commit").write_text(COMMIT)
    shutil.rmtree(target, ignore_errors=True)
    unpacked.rename(target)


def fetch_models(folder):
    folder.mkdir(parents=True, exist_ok=True)
    marks = [folder / f".done-{name}-{revision[:12]}" for _, revision, name, _, _ in MODELS]
    missing = [(m, k) for m, k in zip(MODELS, marks) if not k.exists()]
    if not missing:
        return
    present = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e9
    need = max(sum(m[4] for m in MODELS) - present, 0) + 10
    free = shutil.disk_usage(folder).free / 1e9
    if free < need:
        sys.exit(f"LỖI: cần khoảng {need:.0f} GB trống tại {folder} nhưng chỉ còn {free:.0f} GB. "
                 "Có thể đổi LOCAL_MODELS_DIR trong config.env sang ổ đĩa khác.")
    for (repo, revision, name, patterns, size), mark in missing:
        print(f"Tải {repo} (khoảng {size} GB)...", flush=True)
        snapshot_download(repo, revision=revision, local_dir=folder / name,
                          allow_patterns=patterns, max_workers=4)
        mark.touch()
