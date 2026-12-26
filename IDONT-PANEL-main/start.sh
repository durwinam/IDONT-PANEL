#!/usr/bin/env bash
set -Eeuo pipefail

ROLE="${ROLE:-all-in-one}"

if [ "${ROLE}" = "node" ]; then
    exec python node_worker.py
elif [ "${ROLE}" = "scheduler" ]; then
    exec python scheduler_worker.py
else
    VERSION="$(python -c 'from app.version import __version__; print(__version__)')"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting IDONT PANEL ${VERSION} (${ROLE})..."
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Applying database migrations..."
    python -m alembic upgrade head
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Database migrations are up to date."
    exec python main.py
fi
