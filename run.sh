#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    echo "Python was not found on PATH." >&2
    exit 1
fi

"$PYTHON" -m pip install -r requirements.txt
"$PYTHON" -m fred_desk
