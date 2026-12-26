#!/usr/bin/env bash
# Chạy trên server GPU, do video/mc/gpu_tu_xa.py gọi: bash code/chay.sh viec/<mã việc>
# Mọi thứ nằm trong thư mục chứa code/: conda (nếu máy chưa có), môi trường env/, models/, third_party/.
# Lần đầu tự cài thư viện và tải khoảng 93 GB model; các lần sau dùng lại.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOB="$(cd "$1" && pwd)"
ENV="$ROOT/env"
LOCK="$ROOT/code/requirements.lock.txt"
trap 'code=$?; echo "$code" > "$JOB/ma-loi"' EXIT
trap 'exit 143' TERM
die() { echo "LỖI: $*"; exit 1; }
command -v nvidia-smi >/dev/null || die "server này không có nvidia-smi"

find_conda() {
    local parent name bin
    for parent in "$ROOT" "$HOME" /opt; do
        for name in miniforge3 miniconda3 anaconda3 mambaforge conda; do
            [[ -x "$parent/$name/bin/conda" ]] && { echo "$parent/$name/bin/conda"; return; }
        done
    done
    bin="${CONDA_EXE:-$(type -P conda || true)}"
    [[ -x "$bin" ]] && echo "$bin"
}
if ! CONDA="$(find_conda)"; then
    echo "Server chưa có conda, đang cài Miniforge vào $ROOT..."
    curl -fsSL --retry 3 -o "$ROOT/miniforge.sh" \
        https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh || die "không tải được Miniforge"
    bash "$ROOT/miniforge.sh" -b -u -p "$ROOT/miniforge3" >/dev/null || die "không cài được Miniforge"
    rm "$ROOT/miniforge.sh"
    CONDA="$ROOT/miniforge3/bin/conda"
fi
MARK="$ENV/.xong-$(sha256sum "$LOCK" | cut -c1-16)"
if [[ ! -f "$MARK" ]]; then
    echo "Cài môi trường Python và ffmpeg, chỉ lần đầu..."
    [[ -x "$ENV/bin/python" ]] || "$CONDA" create -y -q -p "$ENV" --override-channels -c conda-forge python=3.10 pip "ffmpeg>=6" >/dev/null \
        || die "không tạo được môi trường conda"
    "$ENV/bin/python" -m pip install -q --no-deps -r "$LOCK" --extra-index-url https://download.pytorch.org/whl/cu121 \
        || die "cài thư viện không thành công"
    touch "$MARK"
fi
export PATH="$ENV/bin:$PATH" PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1 PYTHONWARNINGS=ignore
export HF_HOME="$ROOT/hf-cache" HF_HUB_DISABLE_PROGRESS_BARS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True TORCHDYNAMO_DISABLE=1
python "$ROOT/code/viec.py" "$JOB" &
wait $!
