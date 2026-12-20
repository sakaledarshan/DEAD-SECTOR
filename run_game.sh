#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
    exec ".venv/bin/python" main.py "$@"
elif command -v python3 >/dev/null 2>&1; then
    exec python3 main.py "$@"
else
    echo "Python 3 not found. Create a venv with: python3 -m venv .venv && .venv/bin/python -m pip install pygame-ce"
    exit 1
fi
