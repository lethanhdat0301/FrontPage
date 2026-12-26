#!/usr/bin/env bash
# Mở bản tin kèm trang tạo video: http://localhost:5173/video/
set -euo pipefail
export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
if ! cmp -s "$ROOT/requirements.txt" "$VENV/ok"; then   # cài lại khi requirements.txt thay đổi
    echo "Đang cài thư viện Python, chỉ lần đầu..."
    [[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
    "$VENV/bin/python" -m pip install -q --disable-pip-version-check -r "$ROOT/requirements.txt"
    cp "$ROOT/requirements.txt" "$VENV/ok"
fi
if [[ ! -d "$ROOT/node_modules/playwright-core" ]]; then
    (cd "$ROOT" && npm ci --no-audit --no-fund) || echo "CẢNH BÁO: chưa có Node.js, chưa dựng được video MC hoạt hình."
fi
exec "$VENV/bin/python" "$ROOT/server.py" "$@"
