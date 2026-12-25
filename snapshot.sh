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

export TZ="${TZ:-America/Chicago}"
mkdir -p .cache/snapshots
LOG=".cache/snapshots/cron.log"

if [[ "${1:-}" == "--print-cron" ]]; then
    ROOT="$(pwd)"
    cat <<EOF
# HawkEconomy evening snapshot at 5:00 PM America/Chicago
CRON_TZ=America/Chicago
0 17 * * * $ROOT/snapshot.sh
EOF
    exit 0
fi

if [[ "${1:-}" == "--install-cron" ]]; then
    ROOT="$(pwd)"
    LINE="0 17 * * * $ROOT/snapshot.sh"
    EXISTING="$(crontab -l 2>/dev/null || true)"
    if printf '%s\n' "$EXISTING" | grep -F "$ROOT/snapshot.sh" >/dev/null; then
        echo "Cron already runs $ROOT/snapshot.sh"
        exit 0
    fi
    {
        printf '%s\n' "$EXISTING"
        echo "CRON_TZ=America/Chicago"
        echo "$LINE"
    } | grep -v '^$' | crontab -
    echo "Installed cron: 5:00 PM America/Chicago -> $ROOT/snapshot.sh"
    exit 0
fi

{
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] starting economy snapshot"
    "$PYTHON" -m fred_desk snapshot
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] snapshot finished"
} 2>&1 | tee -a "$LOG"
