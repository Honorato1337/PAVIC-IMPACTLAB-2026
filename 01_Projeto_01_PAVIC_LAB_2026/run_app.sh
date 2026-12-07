#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -f build/libpavic_engine.so ]]; then
    echo "Compilando engine nativa C++ / OpenMP / CUDA / V4L2..."
    make
fi

exec /usr/bin/python3 -m app.main_window "$@"
