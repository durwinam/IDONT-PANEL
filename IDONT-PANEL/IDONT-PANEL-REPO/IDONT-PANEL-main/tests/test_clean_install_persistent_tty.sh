#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
bash -n "$ROOT/install.sh"
# --yes must never force a TLS mode or redirect the installer stdin to /dev/null.
if grep -Fq 'SAFE_ARGS+=(--no-ssl)' "$ROOT/install.sh"; then
  echo '--yes must not silently choose no-SSL' >&2; exit 1
fi
if grep -Fq 'nohup setsid env IDONT_PANEL_BACKGROUND_WORKER=1 bash "$WRAPPER_PATH"' "$ROOT/install.sh"; then
  echo 'Interactive clean install must not run with detached /dev/null stdin' >&2; exit 1
fi
grep -Fq 'tmux new-session -d -s "$SESSION"' "$ROOT/install.sh"
grep -Fq 'exec tmux attach-session -t "$SESSION"' "$ROOT/install.sh"
grep -Fq 'flock -n 9' "$ROOT/install.sh"
grep -Fq 'exec bash "$SAFE_INSTALLER" "${SAFE_ARGS[@]}"' "$ROOT/install.sh"
grep -Fq 'read -r -p "Select SSL option [1-4] (default: 1): " SSL_CHOICE' "$ROOT/install-pro-safe.sh"
echo 'Persistent interactive clean-install tests passed.'
