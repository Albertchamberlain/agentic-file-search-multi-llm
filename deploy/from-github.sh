#!/usr/bin/env bash
# Clone/update Albertchamberlain fork and restart in tmux (conda env afs).
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/Albertchamberlain/agentic-file-search-multi-llm.git}"
BRANCH="${BRANCH:-feat/multi-llm-provider}"
APP_DIR="${APP_DIR:-$HOME/agentic-file-search}"
SESSION="${SESSION:-afs-deploy}"
PORT="${PORT:-8020}"
ENV_BACKUP="/tmp/agentic-file-search.env.bak"

log() { echo "[deploy-zh] $*"; }

backup_env() {
  if [[ -f "$APP_DIR/.env" ]]; then
    cp "$APP_DIR/.env" "$ENV_BACKUP"
    log "Backed up .env"
  fi
}

restore_env() {
  if [[ -f "$ENV_BACKUP" ]]; then
    cp "$ENV_BACKUP" "$APP_DIR/.env"
    log "Restored .env"
  elif [[ ! -f "$APP_DIR/.env" ]]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    log "Created .env from example — set API keys"
  fi
  grep -q '^FS_EXPLORER_LOCALE=' "$APP_DIR/.env" || echo 'FS_EXPLORER_LOCALE=zh-CN' >> "$APP_DIR/.env"
}

clone_or_pull() {
  if [[ -d "$APP_DIR/.git" ]]; then
    log "Updating existing clone..."
    git -C "$APP_DIR" fetch origin
    git -C "$APP_DIR" checkout "$BRANCH"
    git -C "$APP_DIR" reset --hard "origin/$BRANCH"
  else
    log "Cloning $REPO_URL ($BRANCH)..."
    rm -rf "$APP_DIR"
    git clone --branch "$BRANCH" --depth 1 "$REPO_URL" "$APP_DIR"
  fi
}

install_deps() {
  # shellcheck disable=SC1091
  source "$HOME/miniconda3/etc/profile.d/conda.sh"
  conda activate afs
  cd "$APP_DIR"
  pip install -U pip wheel
  pip install -e .
}

write_run_script() {
  cat > "$APP_DIR/run-server.sh" << RUNEOF
#!/usr/bin/env bash
set -euo pipefail
cd "$APP_DIR"
CONDA_SH="\$HOME/miniconda3/etc/profile.d/conda.sh"
# shellcheck disable=SC1090
source "\$CONDA_SH"
conda activate afs
set -a
source .env
set +a
exec uvicorn fs_explorer.server:app --host 0.0.0.0 --port ${PORT}
RUNEOF
  chmod +x "$APP_DIR/run-server.sh"

  cat > "$APP_DIR/start-tmux.sh" << TMUXEOF
#!/usr/bin/env bash
set -euo pipefail
SESSION="${SESSION}"
RUN_SCRIPT="${APP_DIR}/run-server.sh"
pkill -f 'uvicorn fs_explorer.server:app' 2>/dev/null || true
sleep 1
tmux kill-session -t "\$SESSION" 2>/dev/null || true
tmux new-session -d -s "\$SESSION"
tmux send-keys -t "\$SESSION" "cd ${APP_DIR}" Enter
sleep 0.5
tmux send-keys -t "\$SESSION" "\$RUN_SCRIPT" Enter
TMUXEOF
  chmod +x "$APP_DIR/start-tmux.sh"
}

start_tmux() {
  bash "$APP_DIR/start-tmux.sh"
  sleep 6
  curl -sf -o /dev/null -w "http=%{http_code}\n" "http://127.0.0.1:${PORT}/" || true
  tmux capture-pane -t "$SESSION" -p | tail -10 || true
}

backup_env
clone_or_pull
restore_env
install_deps
write_run_script
start_tmux
log "Done. Web UI: http://$(hostname -I | awk '{print $1}'):${PORT}/"
log "Attach: tmux attach -t ${SESSION}"
