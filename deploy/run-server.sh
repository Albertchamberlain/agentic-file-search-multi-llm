#!/usr/bin/env bash
set -euo pipefail
cd ~/agentic-file-search

CONDA_SH="$HOME/miniconda3/etc/profile.d/conda.sh"
if [[ ! -f "$CONDA_SH" && -f "$HOME/miniforge3/etc/profile.d/conda.sh" ]]; then
  CONDA_SH="$HOME/miniforge3/etc/profile.d/conda.sh"
fi
# shellcheck disable=SC1090
source "$CONDA_SH"
conda activate afs

set -a
source .env
set +a

exec uvicorn fs_explorer.server:app --host 0.0.0.0 --port 8020
