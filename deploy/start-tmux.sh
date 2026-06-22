#!/usr/bin/env bash
set -euo pipefail

SESSION="afs-deploy"
RUN_SCRIPT="/home/bx/agentic-file-search/run-server.sh"

pkill -f 'uvicorn fs_explorer.server:app' 2>/dev/null || true
sleep 1
tmux kill-session -t "$SESSION" 2>/dev/null || true
tmux new-session -d -s "$SESSION"
tmux send-keys -t "$SESSION" "cd ~/agentic-file-search" Enter
sleep 0.5
tmux send-keys -t "$SESSION" "$RUN_SCRIPT" Enter
sleep 2
tmux ls
echo "--- pane ---"
tmux capture-pane -t "$SESSION" -p | tail -20
