#!/usr/bin/env bash
# IDONT PANEL infrastructure self-repair. Safe/idempotent; runs after a verified update.
# Never reboots the host and never touches the database contents.
set -uo pipefail
APP_DIR="${APP_DIR:-/opt/idontpanel}"
[[ -d "$APP_DIR" ]] || { [[ -d /opt/pasarguardpro ]] && APP_DIR=/opt/pasarguardpro; }
say(){ printf '[IDONT infra-repair] %s\n' "$*"; }
cd "$APP_DIR" 2>/dev/null || { say "install dir not found; skipping"; exit 0; }
COMPOSE=(docker compose --project-directory "$APP_DIR")

# 1. Docker must start on boot and be running.
if command -v systemctl >/dev/null 2>&1; then
  systemctl enable docker >/dev/null 2>&1 || true
  systemctl is-active --quiet docker || systemctl start docker || true
fi

# 2. Make sure every compose service is up (db, pgbouncer, panel) without rebuilding.
"${COMPOSE[@]}" up -d --no-build >/dev/null 2>&1 || say "compose up reported an error"

# 3. Restart policy: containers that crashed must come back by themselves.
for cid in $("${COMPOSE[@]}" ps -aq 2>/dev/null); do
  docker update --restart unless-stopped "$cid" >/dev/null 2>&1 || true
done

# 4. Required .env keys (append only when missing; never overwrite values).
ensure_env(){ grep -qE "^[[:space:]]*$1=" .env 2>/dev/null || { printf '%s=%s\n' "$1" "$2" >> .env; say "added $1"; }; }
if [[ -s .env ]]; then
  ensure_env UVICORN_HOST 0.0.0.0
  ensure_env UVICORN_PORT 8000
fi

# 5. Wait for the panel container to be healthy, restart once if it is not.
pid="$("${COMPOSE[@]}" ps -aq pasarguard 2>/dev/null | head -n1)"
if [[ -n "$pid" ]]; then
  ok=0
  for _ in $(seq 1 40); do
    st="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$pid" 2>/dev/null)"
    [[ "$st" == healthy || "$st" == running ]] && { ok=1; break; }
    sleep 3
  done
  if [[ "$ok" != 1 ]]; then say "panel not healthy; restarting once"; docker restart "$pid" >/dev/null 2>&1 || true; fi
fi

# 6. Free disk: dangling images and build cache older than 24h only.
docker image prune -f >/dev/null 2>&1 || true
docker builder prune -f --filter 'until=24h' >/dev/null 2>&1 || true
say "done"
exit 0
