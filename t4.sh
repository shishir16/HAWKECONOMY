#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
ROOT="$(pwd)"
SESSION="${T4_SESSION:-hawkeconomy-t4}"

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    echo "Python was not found on PATH." >&2
    exit 1
fi

if ! command -v tmux >/dev/null 2>&1; then
    echo "tmux was not found on PATH." >&2
    exit 1
fi

attach_session() {
    if [[ -n "${TMUX:-}" ]]; then
        exec tmux switch-client -t "$SESSION"
    fi
    exec tmux attach-session -t "$SESSION"
}

if tmux has-session -t "$SESSION" 2>/dev/null; then
    attach_session
fi

"$PYTHON" -m pip install -r requirements.txt

APP_CMD="cd $(printf '%q' "$ROOT") && exec $(printf '%q' "$PYTHON") -m fred_desk"

tmux new-session -d -s "$SESSION" -n desk "$APP_CMD"
tmux split-window -h -t "$SESSION:desk" "$APP_CMD"
tmux split-window -v -t "$SESSION:desk" "$APP_CMD"
tmux select-pane -t "$SESSION:desk.0"
tmux split-window -v -t "$SESSION:desk.0" "$APP_CMD"
tmux select-layout -t "$SESSION:desk" tiled

tmux set-option -t "$SESSION" mouse on
tmux set-option -t "$SESSION" pane-border-status top
tmux select-pane -t "$SESSION:desk.0" -T "HawkEconomy 1"
tmux select-pane -t "$SESSION:desk.1" -T "HawkEconomy 2"
tmux select-pane -t "$SESSION:desk.2" -T "HawkEconomy 3"
tmux select-pane -t "$SESSION:desk.3" -T "HawkEconomy 4"
tmux select-pane -t "$SESSION:desk.0"

attach_session
