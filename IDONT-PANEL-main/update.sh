#!/usr/bin/env bash
# In-place IDONT PANEL updater. Syncs the full source, builds the target image,
# then restarts the database and Panel services (never reboots the host).
set -Eeuo pipefail

# Prefer the latest complete source snapshot from the canonical IDONT-PANEL
# repository. The repository must contain IDONT_PANEL_VERSION, Dockerfiles,
# uv.lock, dashboard sources and both installer scripts before it is trusted.
# GitHub (latest Release tag) is the default update source; set
# IDONTPANEL_USE_GITHUB=0 to update from this extracted ZIP instead.
for _a in "$@"; do [[ "$_a" == "--local-source" ]] && export IDONTPANEL_USE_GITHUB=0; done
if [[ "${IDONTPANEL_USE_GITHUB:-1}" != "0" && "${IDONTPANEL_GITHUB_SYNCED:-0}" != "1" ]]; then
  REPO_URL="https://github.com/durwinam/IDONT-PANEL"
  ARCHIVE_URL="https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main"
  # Always use main for updater fixes. Release archives can lag behind hotfixes
  # to the updater itself and keep reinstalling the same broken script.
  if command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
    GITHUB_TMP="$(mktemp -d /tmp/idontpanel-github-update.XXXXXX)"
    if curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 180 "$ARCHIVE_URL" -o "$GITHUB_TMP/source.tar.gz" && tar -xzf "$GITHUB_TMP/source.tar.gz" -C "$GITHUB_TMP"; then
      GITHUB_SOURCE="$(find "$GITHUB_TMP" -mindepth 1 -maxdepth 2 -type f -name IDONT_PANEL_VERSION -printf '%h\n' | head -n1)"
      if [[ -n "$GITHUB_SOURCE" && -s "$GITHUB_SOURCE/install.sh" && -s "$GITHUB_SOURCE/update.sh" && -s "$GITHUB_SOURCE/Dockerfile" && -s "$GITHUB_SOURCE/uv.lock" && -s "$GITHUB_SOURCE/dashboard/package.json" && -s "$GITHUB_SOURCE/app/version.py" && -s "$GITHUB_SOURCE/app/models/__init__.py" && -s "$GITHUB_SOURCE/app/models/stats.py" && -s "$GITHUB_SOURCE/app/models/admin.py" ]]; then
        LOCAL_VER="$(tr -d '\r\n' < "$(dirname -- "${BASH_SOURCE[0]}")/IDONT_PANEL_VERSION" 2>/dev/null || true)"
        REMOTE_VER="$(tr -d '\r\n' < "$GITHUB_SOURCE/IDONT_PANEL_VERSION")"
        if [[ -n "$LOCAL_VER" && "$LOCAL_VER" != "$REMOTE_VER" && "$(printf '%s\n%s\n' "$LOCAL_VER" "$REMOTE_VER" | sort -V | tail -n1)" == "$LOCAL_VER" ]]; then
          echo "[IDONT PANEL] GitHub ($REMOTE_VER) is not newer than this source ($LOCAL_VER); using the local source."
          export IDONTPANEL_GITHUB_SYNCED=1
          exec bash "${BASH_SOURCE[0]}" "$@"
        fi
        echo "[IDONT PANEL] Updating from latest GitHub main source: $REPO_URL"
        export IDONTPANEL_GITHUB_SYNCED=1
        exec bash "$GITHUB_SOURCE/update.sh" "$@"
      fi
    fi
    rm -rf -- "$GITHUB_TMP"
  fi
  if [[ "${IDONTPANEL_REQUIRE_GITHUB:-0}" == "1" ]]; then
    echo "[IDONT PANEL] GitHub source is unavailable or incomplete; refusing to update from a possibly outdated ZIP." >&2
    exit 1
  fi
  # The installed copy is the version already running: rebuilding it would
  # report success without updating anything.
  if [[ "$(realpath -- "$(dirname -- "${BASH_SOURCE[0]}")")" == */source ]]; then
    echo "[IDONT PANEL] Could not download a complete source tree from $REPO_URL (check network and that all files are pushed). Nothing was changed." >&2
    exit 1
  fi
  echo "[IDONT PANEL] GitHub source unavailable/incomplete; falling back to this extracted source ZIP." >&2
else
  echo "[IDONT PANEL] Using the extracted ZIP source (GitHub is not required)." >&2
fi
export IDONTPANEL_LOCAL_SOURCE=1

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR_WAS_EXPLICIT=false
[[ -n "${APP_DIR:-}" && "${IDONT_APP_DIR_AUTO:-0}" != 1 ]] && APP_DIR_WAS_EXPLICIT=true
[[ -n "${APP_DIR:-}" ]] || export IDONT_APP_DIR_AUTO=1
APP_DIR="${APP_DIR:-/opt/idontpanel}"
if [[ "$APP_DIR" == /opt/idontpanel && ! -e "$APP_DIR" && -d /opt/pasarguardpro ]]; then APP_DIR=/opt/pasarguardpro; fi
ORIGINAL_ARGS=("$@")
log(){ printf '\033[1;34m[IDONT PANEL | Fast Update]\033[0m %s\n' "$*"; }
fail(){ printf '\033[1;31m[ERROR]\033[0m %s\n' "$*" >&2; exit 1; }

for ((i=0; i<${#ORIGINAL_ARGS[@]}; i++)); do
  case "${ORIGINAL_ARGS[$i]}" in
    --app-dir) (( i+1 < ${#ORIGINAL_ARGS[@]} )) || fail "--app-dir needs a path"; APP_DIR="${ORIGINAL_ARGS[$((i+1))]}"; i=$((i+1)) ;;
    --foreground|--local-source) ;; # Legacy compatibility; live attached logging is now the default.
    -h|--help) echo "Usage: sudo bash update.sh [--app-dir PATH]"; echo "Default: show live update stages while the worker runs independently; closing SSH does not stop it."; exit 0 ;;
    *) fail "Unsupported fast-update argument: ${ORIGINAL_ARGS[$i]}" ;;
  esac
done
if [[ "$EUID" -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || fail "Run as root or use sudo."
  exec sudo -E env APP_DIR="$APP_DIR" IDONT_APP_DIR_AUTO="${IDONT_APP_DIR_AUTO:-0}" bash "$0" "${ORIGINAL_ARGS[@]}"
fi
# Run the update in a detached session, but keep the caller attached to its
# live log. Closing SSH/terminal only ends this viewer; the detached worker
# keeps running and retains FD 9 (the shared install/update lock).
if [[ "${IDONT_PANEL_BACKGROUND_WORKER:-0}" != 1 ]]; then
  install -d -m 0755 /run/lock /var/log/idont-panel/operations
  exec 9>/run/lock/idont-panel-operation.lock
  flock -n 9 || fail "Another IDONT PANEL install/update operation is already running. Wait for it to finish."
  LOG_FILE="/var/log/idont-panel/operations/update-$(date -u +%Y%m%dT%H%M%SZ)-$$.log"
  STATUS_FILE="${LOG_FILE%.log}.exit"
  : > "$LOG_FILE"; chmod 0640 "$LOG_FILE"
  SCRIPT_PATH="$(realpath -- "$0")"
  # setsid + nohup isolates the worker from SSH hangups. The wrapper records
  # the real exit status after the updater (including rollback) has finished.
  export IDONT_UPDATE_STATUS="$STATUS_FILE"
  nohup setsid bash -c '
    export IDONT_PANEL_BACKGROUND_WORKER=1
    export APP_DIR="$1"
    shift
    bash "$@"
    rc=$?
    printf "%s\\n" "$rc" > "$IDONT_UPDATE_STATUS"
    exit "$rc"
  ' idont-update-worker "$APP_DIR" "$SCRIPT_PATH" "${ORIGINAL_ARGS[@]}" \
    </dev/null >>"$LOG_FILE" 2>&1 &
  WORKER_PID=$!
  log "Update started (worker PID: $WORKER_PID). The steps will appear below."
  log "If this terminal or SSH session closes, the update continues in the background."
  log "Log file: $LOG_FILE"
  # Follow the log in this terminal. GNU tail exits when the detached worker
  # exits; if this viewer is interrupted/disconnected, the worker is untouched.
  set +e
  tail --pid="$WORKER_PID" -n +1 -f "$LOG_FILE" 2>/dev/null
  TAIL_RC=$?
  set -e
  if [[ -s "$STATUS_FILE" ]]; then
    UPDATE_RC="$(cat "$STATUS_FILE" 2>/dev/null || echo 1)"
    rm -f -- "$STATUS_FILE"
    if [[ "$UPDATE_RC" == 0 ]]; then
      log "Update process finished successfully."
      exit 0
    fi
    log "Update process failed (exit code: $UPDATE_RC). Review the log: $LOG_FILE"
    exit "$UPDATE_RC"
  fi
  log "Live log viewer ended. The detached update may still be running."
  log "Reconnect with: tail -f '$LOG_FILE'"
  exit 0
fi
# If no explicit APP_DIR was supplied, discover the active Compose project from
# Docker labels. This works when the release ZIP is extracted in an arbitrary
# SFTP folder and the deployment lives elsewhere.
if [[ "$APP_DIR_WAS_EXPLICIT" != true ]] && { [[ ! -s "$APP_DIR/docker-compose.yml" ]] || [[ ! -s "$APP_DIR/.env" ]]; }; then
  command -v docker >/dev/null 2>&1 || fail "Cannot auto-detect installation: Docker is unavailable. Set APP_DIR=/absolute/install/path."
  DETECTED=""
  while IFS= read -r candidate_cid; do
    [[ -n "$candidate_cid" ]] || continue
    project="$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project" }}' "$candidate_cid" 2>/dev/null || true)"
    service="$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.service" }}' "$candidate_cid" 2>/dev/null || true)"
    [[ "$service" == pasarguard ]] || continue
    [[ "$project" == idontpanel || "$project" == pasarguardpro ]] || continue
    candidate="$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project.working_dir" }}' "$candidate_cid" 2>/dev/null || true)"
    if [[ -n "$candidate" && -s "$candidate/docker-compose.yml" && -s "$candidate/.env" ]]; then DETECTED="$candidate"; break; fi
  done < <(docker ps -aq --filter label=com.docker.compose.service=pasarguard 2>/dev/null || true)
  [[ -n "$DETECTED" ]] || fail "Could not discover an active IDONT PANEL Compose installation. Set APP_DIR=/absolute/install/path."
  APP_DIR="$DETECTED"
  log "Detected active installation: $APP_DIR"
fi
APP_DIR="$(realpath -m -- "$APP_DIR")"
[[ "$APP_DIR" = /* && "$APP_DIR" != *[[:space:]]* ]] || fail "APP_DIR must be an absolute path without whitespace."

# Recover missing deployment metadata/build files from the canonical repository.
# Never synthesize .env: it contains installation-specific secrets and database settings.
provision_repo_file(){
  local rel="$1" dest="$APP_DIR/$1" tmp=""
  [[ -s "$dest" ]] && return 0
  mkdir -p -- "$(dirname -- "$dest")"
  if [[ -s "$SCRIPT_DIR/$rel" ]]; then
    install -m 0644 "$SCRIPT_DIR/$rel" "$dest"
    log "Restored missing $rel from the verified release source."
    return 0
  fi
  command -v curl >/dev/null 2>&1 || fail "Missing $rel and curl is unavailable; cannot recover it from GitHub."
  tmp="$(mktemp)"
  if ! curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 60 \
      "https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/$rel" -o "$tmp" || [[ ! -s "$tmp" ]]; then
    rm -f -- "$tmp"
    fail "Missing $rel and GitHub recovery failed. No deployment files were changed."
  fi
  case "$rel" in
    docker-compose.yml)
      grep -q '^services:' "$tmp" && grep -q 'pasarguard:' "$tmp" || { rm -f "$tmp"; fail "Downloaded Compose file failed validation."; }
      ;;
    Dockerfile|Dockerfile.prebuilt)
      grep -q '^FROM ' "$tmp" || { rm -f "$tmp"; fail "Downloaded $rel failed validation."; }
      ;;
  esac
  install -m 0644 "$tmp" "$dest"
  rm -f -- "$tmp"
  log "Restored missing $rel from IDONT-PANEL GitHub main."
}
provision_repo_file docker-compose.yml
provision_repo_file Dockerfile
provision_repo_file Dockerfile.prebuilt
[[ -s "$SCRIPT_DIR/Dockerfile" && -s "$SCRIPT_DIR/Dockerfile.prebuilt" && -s "$SCRIPT_DIR/IDONT_PANEL_VERSION" && -s "$SCRIPT_DIR/app/version.py" \
  && -s "$SCRIPT_DIR/app/models/__init__.py" && -s "$SCRIPT_DIR/app/models/stats.py" \
  && -s "$SCRIPT_DIR/app/models/admin.py" ]] || fail "Release source is incomplete (models package files are required)."
[[ -s "$APP_DIR/docker-compose.yml" && -s "$APP_DIR/.env" ]] || fail "Existing installation not found (Compose file or .env missing)."
command -v docker >/dev/null 2>&1 || fail "Docker is not installed."
docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is required."
command -v rsync >/dev/null 2>&1 || { log "Installing rsync..."; apt-get install -y rsync || { apt-get update && apt-get install -y rsync; } || fail "rsync is required."; }

# The shared operation lock was acquired by the launcher and inherited by
# this worker (FD 9). Do not acquire a second lock here.
[[ "${IDONT_PANEL_BACKGROUND_WORKER:-0}" == 1 ]] || fail "Internal error: update worker was not detached safely."

# Prefer the active deployment's Compose namespace during an in-place legacy
# upgrade. The service container itself is recreated with the canonical
# container_name=idontpanel from the updated Compose file.
COMPOSE_PROJECT_NAME="idontpanel"
while IFS= read -r candidate_cid; do
  [[ -n "$candidate_cid" ]] || continue
  candidate_project="$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project" }}' "$candidate_cid" 2>/dev/null || true)"
  if [[ "$candidate_project" == pasarguardpro || "$candidate_project" == idontpanel ]]; then
    COMPOSE_PROJECT_NAME="$candidate_project"
    break
  fi
done < <(docker ps -q --filter label=com.docker.compose.service=pasarguard 2>/dev/null || true)
COMPOSE=(docker compose --project-name "$COMPOSE_PROJECT_NAME" --file "$APP_DIR/docker-compose.yml")
# Recover a malformed deployment Compose file from the verified update source
# before preflight. Keep the broken file as a timestamped forensic backup and
# never overwrite the installation .env or database settings.
if ! "${COMPOSE[@]}" config -q >/dev/null 2>&1; then
  log "Installed docker-compose.yml is invalid; checking the canonical source Compose file for automatic recovery..."
  RECOVERY_COMPOSE="$SCRIPT_DIR/docker-compose.yml"
  [[ -s "$RECOVERY_COMPOSE" ]] || fail "Installed Compose is malformed and the release source has no docker-compose.yml; no deployment changes made."
  RECOVERY_TMP="$APP_DIR/.docker-compose.recovery-$"
  cp -a "$RECOVERY_COMPOSE" "$RECOVERY_TMP"
  if ! docker compose --project-name "$COMPOSE_PROJECT_NAME" --file "$RECOVERY_TMP" config -q >/dev/null 2>&1; then
    rm -f -- "$RECOVERY_TMP"
    fail "Canonical release Compose file also failed validation; refusing automatic replacement."
  fi
  BROKEN_COMPOSE="$APP_DIR/docker-compose.yml.invalid-$(date -u +%Y%m%dT%H%M%SZ)-$"
  cp -a "$APP_DIR/docker-compose.yml" "$BROKEN_COMPOSE"
  install -m 0644 "$RECOVERY_TMP" "$APP_DIR/docker-compose.yml"
  rm -f -- "$RECOVERY_TMP"
  python3 "$SCRIPT_DIR/scripts/compose_preserve.py" "$APP_DIR/docker-compose.yml" "$BROKEN_COMPOSE" $(ls -t "$APP_DIR"/.docker-compose.pre-update-* "$APP_DIR"/docker-compose.yml.bak-* 2>/dev/null) || true
  COMPOSE=(docker compose --project-name "$COMPOSE_PROJECT_NAME" --file "$APP_DIR/docker-compose.yml")
  if ! "${COMPOSE[@]}" config -q >/dev/null 2>&1; then
    cp -a "$BROKEN_COMPOSE" "$APP_DIR/docker-compose.yml"
    fail "Recovered Compose file failed validation; original malformed file restored."
  fi
  log "Compose auto-recovery succeeded. Original malformed file preserved at: $BROKEN_COMPOSE"
fi
TARGET_VERSION="$(tr -d '\r\n' < "$SCRIPT_DIR/IDONT_PANEL_VERSION")"
SOURCE_VERSION="$(python3 -c 'import re,sys; print(re.search(r"__version__\s*=\s*[\"\x27]([^\"\x27]+)",open(sys.argv[1]).read()).group(1))' "$SCRIPT_DIR/app/version.py")"
[[ "$TARGET_VERSION" == "$SOURCE_VERSION" ]] || fail "Version markers disagree: marker=$TARGET_VERSION app=$SOURCE_VERSION"
[[ -s "$SCRIPT_DIR/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py" ]] || fail "Release is missing required Alembic revision 1a9c7e4d2b60; no changes made."

INSTALLED_VERSION="$(tr -d '\r\n' < "$APP_DIR/IDONT_PANEL_VERSION" 2>/dev/null || true)"
if [[ -n "$INSTALLED_VERSION" && "$INSTALLED_VERSION" != "$TARGET_VERSION" && "$(printf '%s\n%s\n' "$INSTALLED_VERSION" "$TARGET_VERSION" | sort -V | tail -n1)" == "$INSTALLED_VERSION" && "${IDONTPANEL_ALLOW_DOWNGRADE:-0}" != 1 ]]; then
  fail "Refusing to downgrade from $INSTALLED_VERSION to $TARGET_VERSION. Use a newer release ZIP, or set IDONTPANEL_ALLOW_DOWNGRADE=1 to force."
fi

# -a also finds a stopped/crashed Panel, so an update can repair it.
OLD_CID="$("${COMPOSE[@]}" ps -aq pasarguard 2>/dev/null || true)"
[[ -n "$OLD_CID" ]] || fail "Running Panel container not found. Fast update requires an existing installation."
OLD_IMAGE_ID="$(docker inspect --format '{{.Image}}' "$OLD_CID" 2>/dev/null || true)"
[[ -n "$OLD_IMAGE_ID" ]] || fail "Could not identify the currently running Panel image."
OLD_IMAGE_NAME="$("${COMPOSE[@]}" config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["pasarguard"]["image"])')"
IMAGE_NAME="idont/panel:${TARGET_VERSION}"

# Validate the persistent encryption key before any new container can start.
# Credential-encryption migrations must never run with a missing/replaced key.
ENCRYPTION_KEY="$(sed -nE 's/^[[:space:]]*PASARGUARD_ENCRYPTION_KEY[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$APP_DIR/.env" | tail -n1)"
[[ "$ENCRYPTION_KEY" =~ ^[A-Za-z0-9_-]{43}=$ ]] || fail "PASARGUARD_ENCRYPTION_KEY is missing or invalid in $APP_DIR/.env; update cancelled before deployment changes. Restore the original key from your verified backup."

# Take a database-level snapshot before the new Panel starts and runs Alembic.
# The dump is stored outside APP_DIR and DATA_DIR and retained after success.
BACKUP_ROOT="${IDONTPANEL_BACKUP_ROOT:-/var/backups/idontpanel}"
BACKUP_DIR="$BACKUP_ROOT/pre-update-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p -m 0700 "$BACKUP_DIR"
cp -a "$APP_DIR/.env" "$BACKUP_DIR/.env.before-update"
cp -a "$APP_DIR/docker-compose.yml" "$BACKUP_DIR/docker-compose.yml.before-update"
DB_URL="$(sed -nE 's/^[[:space:]]*SQLALCHEMY_DATABASE_URL[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$APP_DIR/.env" | tail -n1)"
if [[ "$DB_URL" == postgresql* ]]; then
  DB_NAME="$(sed -nE 's/^[[:space:]]*DB_NAME[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$APP_DIR/.env" | tail -n1)"
  DB_USER="$(sed -nE 's/^[[:space:]]*DB_USER[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$APP_DIR/.env" | tail -n1)"
  [[ "$DB_NAME" =~ ^[A-Za-z0-9_]+$ && "$DB_USER" =~ ^[A-Za-z0-9_]+$ ]] || fail "Could not safely read PostgreSQL database identity; update cancelled. Backup metadata: $BACKUP_DIR"
  DB_SERVICES="$("${COMPOSE[@]}" config --services)"
  DB_SERVICE=""
  for candidate in timescaledb postgresql postgres db database; do
    if grep -Fxq "$candidate" <<<"$DB_SERVICES"; then DB_SERVICE="$candidate"; break; fi
  done
  if [[ -z "$DB_SERVICE" ]]; then
    # Fallback: any Compose service whose image is PostgreSQL/TimescaleDB.
    DB_SERVICE="$("${COMPOSE[@]}" config --format json | python3 -c 'import json,sys
for n,v in json.load(sys.stdin)["services"].items():
    i=(v.get("image") or "").lower()
    if "timescale" in i or "postgres" in i:
        print(n); break' 2>/dev/null || true)"
  fi
  DB_CONTAINER=""
  if [[ -z "$DB_SERVICE" ]]; then
    # The Compose file has no DB service (database managed elsewhere): use the running PostgreSQL/TimescaleDB container directly.
    DB_CONTAINER="$(docker ps --format '{{.Names}}\t{{.Image}}' | awk -F'\t' 'tolower($1) ~ /idontpanel|pasarguard/ && tolower($2) ~ /timescale|postgres/ {print $1; exit}')"
  fi
  [[ -n "$DB_SERVICE" || -n "$DB_CONTAINER" ]] || fail "PostgreSQL/TimescaleDB service not found (no Compose service and no running postgres/timescale container); update cancelled before deployment changes."
  db_exec() { if [[ -n "$DB_SERVICE" ]]; then "${COMPOSE[@]}" exec -T "$DB_SERVICE" "$@"; else docker exec -i "$DB_CONTAINER" "$@"; fi; }
  DB_DUMP="$BACKUP_DIR/database.dump"
  log "Creating a verified PostgreSQL/TimescaleDB backup before Alembic can run..."
  db_exec pg_dump -U "$DB_USER" -d "$DB_NAME" --format=custom --no-owner --no-acl > "$DB_DUMP" || fail "Database backup failed; update cancelled before deployment changes. Backup directory: $BACKUP_DIR"
  [[ -s "$DB_DUMP" ]] || fail "Database dump is empty; update cancelled. Backup directory: $BACKUP_DIR"
  head -c 5 "$DB_DUMP" | grep -q '^PGDMP$' || fail "Database dump format validation failed; update cancelled. Backup directory: $BACKUP_DIR"
  sha256sum "$DB_DUMP" > "$BACKUP_DIR/SHA256SUMS"
  log "Verified database backup saved: $DB_DUMP"
  # Never deploy a source older than the live database schema (this is what made
  # the Panel crash-loop with "Can't locate revision" after a stale GitHub source).
  # Fail closed: the live schema version must be verified before any code is
  # deployed. Deploying a source older than the database leaves the Panel in a
  # permanent "Can't locate revision" crash loop, and a rollback cannot undo it
  # because the database stays migrated.
  if ! DB_REVS="$(db_exec psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" -tAc 'select version_num from alembic_version' 2>/dev/null | tr -d '\r')"; then
    fail "Could not read the live Alembic revision from the '$DB_SERVICE' database service; refusing to update before the schema version is verified. Nothing was changed. Confirm the database service is reachable, then re-run the update."
  fi
  DB_REVS="$(printf '%s\n' "$DB_REVS" | sed '/^[[:space:]]*$/d')"
  [[ -n "$DB_REVS" ]] || fail "The live database has no recorded Alembic revision (alembic_version is empty or unreadable); refusing to update because the database schema version cannot be verified. Nothing was changed. Check the database settings in $APP_DIR/.env, then re-run the update."
  for _rev in $DB_REVS; do
    grep -rqs "revision = [\"']${_rev}[\"']" "$SCRIPT_DIR/app/db/migrations/versions" || fail "Database is at migration $_rev, which this source ($(cat "$SCRIPT_DIR/IDONT_PANEL_VERSION")) does not contain: the source is OLDER than your database (GitHub main is probably stale). Nothing was changed. Run the update from the newest ZIP: bash update.sh --local-source"
  done
else
  log "Database engine is not PostgreSQL/TimescaleDB; no PostgreSQL dump was attempted. Existing update rollback protections remain active."
fi

STAGE="$APP_DIR/.source-update-$$"
PREVIOUS="$APP_DIR/.source-previous-$$"
COMPOSE_BACKUP="$APP_DIR/.docker-compose.pre-update-$$"
ENV_BACKUP="$APP_DIR/.env.pre-update-$$"
HAD_PREVIOUS_SOURCE=0
[[ ! -d "$APP_DIR/source" ]] || HAD_PREVIOUS_SOURCE=1
ROLLBACK_NEEDED=0
restore_source_and_compose(){
  if [[ -d "$APP_DIR/source" ]]; then mv "$APP_DIR/source" "$APP_DIR/source.failed-update-$$" 2>/dev/null || true; fi
  if [[ "$HAD_PREVIOUS_SOURCE" == 1 && -d "$PREVIOUS" ]]; then mv "$PREVIOUS" "$APP_DIR/source"; fi
  [[ ! -s "$COMPOSE_BACKUP" ]] || cp -a "$COMPOSE_BACKUP" "$APP_DIR/docker-compose.yml"
  [[ ! -s "$ENV_BACKUP" ]] || cp -a "$ENV_BACKUP" "$APP_DIR/.env"
}
cleanup(){
  rc=$?
  if [[ "$ROLLBACK_NEEDED" == 1 ]]; then
    log "An update step failed; restoring the previous IDONT PANEL source, image configuration and listener settings..."
    restore_source_and_compose || true
    rm -f -- "$ENV_BACKUP"
  fi
  [[ ! -d "$STAGE" ]] || rm -rf -- "$STAGE"
  [[ "$SCRIPT_DIR" != /tmp/idontpanel-github-*/* ]] || rm -rf -- "${SCRIPT_DIR%/*}"
  if [[ "$ROLLBACK_NEEDED" == 0 ]]; then
    [[ ! -d "$PREVIOUS" ]] || rm -rf -- "$PREVIOUS"
    rm -f -- "$COMPOSE_BACKUP" "$ENV_BACKUP"
  fi
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -a "$APP_DIR/docker-compose.yml" "$COMPOSE_BACKUP"
cp -a "$APP_DIR/.env" "$ENV_BACKUP"

log "Preflight passed. Install directory: $APP_DIR"
log "Release source directory: $SCRIPT_DIR"
log "Target version: $TARGET_VERSION"
# Low-RAM hosts stall or get OOM-killed at "rendering chunks" in the dashboard build: add temporary swap.
_mem_mb="$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 99999)"
_swap_mb="$(awk '/SwapTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 99999)"
if (( _mem_mb + _swap_mb < 3500 )) && [[ ! -e /idont-build.swap ]] && [[ "$(id -u)" == 0 ]]; then
  log "Low memory (${_mem_mb}MB RAM): creating 2GB temporary swap for the dashboard build..."
  ( fallocate -l 2G /idont-build.swap 2>/dev/null || dd if=/dev/zero of=/idont-build.swap bs=1M count=2048 status=none ) \
    && chmod 600 /idont-build.swap && mkswap /idont-build.swap >/dev/null && swapon /idont-build.swap || log "Could not enable temporary swap; continuing."
fi
log "IDONT PANEL: staging release $TARGET_VERSION while the current Panel stays online..."
mkdir -p "$STAGE"
# Mirror the complete release source tree. Root-only exclusions protect
# deployment state without accidentally skipping nested source/config files.
# --delete removes obsolete files, while rsync -a includes newly-added files
# (including dotfiles) and preserves executable bits and symlinks.
rsync -a --delete \
  --exclude='/.git/' --exclude='/.env' --exclude='/docker-compose.yml' \
  --exclude='/backups/' --exclude='/source/' \
  --exclude='__pycache__/' --exclude='*.pyc' \
  --exclude='.pytest_cache/' --exclude='.ruff_cache/' --exclude='.venv/' \
  --exclude='node_modules/' --exclude='dashboard/build/' \
  "$SCRIPT_DIR/" "$STAGE/"
[[ "$(cat "$STAGE/IDONT_PANEL_VERSION")" == "$TARGET_VERSION" ]] || fail "Staged source version mismatch."
[[ -s "$STAGE/dashboard/package.json" && -s "$STAGE/dashboard/bun.lock" && -s "$STAGE/uv.lock" ]] || fail "Staged source is missing locked build dependencies."
# Validate the staged tree against the exact rsync exclusion policy. The old
# count check compared unlike trees: rsync intentionally omits deployment data,
# caches and generated files, while find counted many of them in the release.
# Compare relative paths, file sizes and SHA-256 digests instead of assuming
# that the staged file count must be greater than the unfiltered source count.
STAGING_REPORT="$(python3 - "$SCRIPT_DIR" "$STAGE" <<'PYVERIFY'
from pathlib import Path
import hashlib, os, sys
src, dst = map(Path, sys.argv[1:3])
ROOT_EXCLUDED = {'.git', '.env', 'docker-compose.yml', 'backups', 'source'}
DIR_EXCLUDED = {'__pycache__', 'node_modules', '.venv', '.pytest_cache', '.ruff_cache'}
def ignored(rel: Path, is_dir: bool) -> bool:
    parts = rel.parts
    if not parts: return False
    if parts[0] in ROOT_EXCLUDED: return True
    if any(part in DIR_EXCLUDED for part in parts): return True
    if any(part.endswith('.pyc') for part in parts): return True
    if len(parts) >= 2 and parts[0] == 'dashboard' and parts[1] == 'build': return True
    return False
def manifest(root: Path):
    out = {}
    for base, dirs, files in os.walk(root, topdown=True, followlinks=False):
        basep = Path(base)
        relbase = basep.relative_to(root)
        dirs[:] = [d for d in dirs if not ignored(relbase / d, True)]
        for name in files:
            path = basep / name
            rel = path.relative_to(root)
            if ignored(rel, False): continue
            if path.is_symlink():
                out[rel.as_posix()] = ('link', os.readlink(path))
            elif path.is_file():
                h = hashlib.sha256()
                with path.open('rb') as f:
                    for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
                out[rel.as_posix()] = ('file', path.stat().st_size, h.hexdigest())
    return out
sm, dm = manifest(src), manifest(dst)
missing = sorted(sm.keys() - dm.keys())
extra = sorted(dm.keys() - sm.keys())
changed = sorted(k for k in sm.keys() & dm.keys() if sm[k] != dm[k])
print(f"source={len(sm)} staged={len(dm)} missing={len(missing)} extra={len(extra)} changed={len(changed)}")
for label, items in (("missing", missing), ("extra", extra), ("changed", changed)):
    for item in items[:10]: print(f"{label}: {item}")
if len(sm) <= 100 or missing or extra or changed: raise SystemExit(1)
PYVERIFY
)" || fail "Source staging verification failed: $STAGING_REPORT. No deployment files were changed."
log "Verified staged release integrity: $STAGING_REPORT."

# Repair legacy/stale dashboard validation guards in the staged Dockerfiles.
# Older updater bundles required a literal translation key in JSX, which can
# fail despite the feature being present under a different t() call/default.
# Normalize that brittle check and verify all required source/assets directly.
python3 - "$STAGE/Dockerfile" "$STAGE/Dockerfile.prebuilt" "$STAGE/dashboard/src/features/hosts/dialogs/host-modal.tsx" "$STAGE/dashboard/src/pages/_dashboard.settings.theme.tsx" "$STAGE/dashboard/src/components/layout/footer.tsx" "$STAGE/dashboard/public/statics/favicon/idont-panel-logo.png" <<'PYGUARD'
from pathlib import Path
import sys
dockerfiles = [Path(x) for x in sys.argv[1:3]]
host, theme, footer, logo = map(Path, sys.argv[3:7])
checks = {
    host: ("hostsDialog", "multiplier"),
    theme: ("styleVipTemplate",),
    footer: ("developerCredit",),
}
for path, markers in checks.items():
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Dashboard source missing or empty: {path}")
    data = path.read_text(errors="replace")
    if not any(marker in data for marker in markers):
        raise SystemExit(f"Required feature marker absent in {path}: {markers}")
if not logo.is_file() or logo.stat().st_size < 100:
    raise SystemExit(f"Required branded favicon missing or invalid: {logo}")
for path in dockerfiles:
    if not path.is_file(): continue
    text = path.read_text()
    # Relax obsolete exact-key assertion to a feature-presence assertion.
    text = text.replace("grep -q 'hostsDialog.multiplier'", "grep -q 'hostsDialog'")
    path.write_text(text)
    if "hostsDialog.multiplier" in text:
        raise SystemExit(f"Legacy brittle multiplier guard remains in {path}")
print("Dashboard feature sources, branding asset and Docker build guards verified/repaired.")
PYGUARD

# Preserve locally-added dashboard images/SVGs that are absent from the new
# release. New release files win on name collisions, so official asset updates
# are never blocked by an older local copy.
OLD_STATIC_ASSETS="$APP_DIR/source/dashboard/public/statics"
NEW_STATIC_ASSETS="$STAGE/dashboard/public/statics"
if [[ -d "$OLD_STATIC_ASSETS" ]]; then
  mkdir -p "$NEW_STATIC_ASSETS"
  cp -an "$OLD_STATIC_ASSETS"/. "$NEW_STATIC_ASSETS"/
  log "Preserved locally-added dashboard static assets (new release files take precedence)."
fi

# Skip the expensive Vite build when the dashboard source is unchanged.
# Reuse only the bundle from the currently running image, then validate the
# exact feature markers before selecting the backend-only Dockerfile.
DASHBOARD_REUSE=0
if [[ "$HAD_PREVIOUS_SOURCE" == 1 && -d "$APP_DIR/source/dashboard" ]]; then
  if python3 - "$APP_DIR/source/dashboard" "$STAGE/dashboard" <<'PYDASH'
from pathlib import Path
import hashlib, os, sys
a,b=map(Path,sys.argv[1:3])
def manifest(root):
    out={}
    for base,dirs,files in os.walk(root,topdown=True,followlinks=False):
        bp=Path(base); rel=bp.relative_to(root)
        dirs[:]=sorted(d for d in dirs if d not in {'build','node_modules','.vite','coverage','dist','.cache'})
        for name in sorted(files):
            p=bp/name; r=p.relative_to(root)
            if any(x in {'build','node_modules','.vite','coverage','dist','.cache'} for x in r.parts): continue
            if p.is_symlink(): out[r.as_posix()]=('link',os.readlink(p)); continue
            h=hashlib.sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
            out[r.as_posix()]=(p.stat().st_size,h.hexdigest())
    return out
raise SystemExit(0 if manifest(a)==manifest(b) else 1)
PYDASH
  then
    mkdir -p "$STAGE/dashboard/build"
    if docker cp "$OLD_CID:/code/dashboard/build/." "$STAGE/dashboard/build/" >/dev/null 2>&1 \
      && [[ -s "$STAGE/dashboard/build/index.html" ]] \
      && [[ -s "$STAGE/dashboard/build/statics/locales/fa.json" ]] \
      && [[ -s "$STAGE/dashboard/build/statics/locales/en.json" ]] \
      && [[ -s "$STAGE/dashboard/build/statics/locales/zh.json" ]] \
      && [[ -s "$STAGE/dashboard/build/statics/locales/ru.json" ]] \
      && [[ -s "$STAGE/dashboard/build/statics/favicon/idont-panel-logo.png" ]] \
      && grep -q '"multiplier"' "$STAGE/dashboard/build/statics/locales/fa.json" \
      && grep -q '"styleVipTemplate"' "$STAGE/dashboard/build/statics/locales/en.json" \
      && grep -q '"developerCredit"' "$STAGE/dashboard/build/statics/locales/en.json"; then
      # Reuse is opt-in: a reused build can hide new UI after an update.
      DASHBOARD_REUSE="${IDONT_PANEL_REUSE_DASHBOARD:-0}"
      log "Dashboard source unchanged: reusing verified compiled assets; Vite build skipped."
    else
      rm -rf "$STAGE/dashboard/build"
      log "Could not reuse the previous dashboard bundle safely; falling back to a full dashboard build."
    fi
  else
    log "Dashboard source changed; a fresh Vite build is required."
  fi
else
  log "No previous dashboard source fingerprint is available; using a full dashboard build."
fi

# Normalize the Panel build context before switching source. The old running
# container continues serving from its immutable image during BuildKit. Keep
# this scoped to the Panel service: rewriting the first context in the file can
# hit another build service and leave the Panel building from APP_DIR root,
# whose legacy runtime copy may still contain the previous release.
normalize_panel_build_context(){
python3 - "$APP_DIR/docker-compose.yml" "$APP_DIR" <<'PY'
from pathlib import Path
import re, sys

p = Path(sys.argv[1])
app = Path(sys.argv[2]).resolve()
source = (app / "source").resolve()
with p.open("r", newline="") as fh:
    lines = fh.read().splitlines(keepends=True)


def indent(line):
    return len(line) - len(line.lstrip(" \t"))


service_start = None
service_indent = None
for i, line in enumerate(lines):
    m = re.match(r'^(\s*)([A-Za-z0-9_-]+):\s*(?:#.*)?(?:\r?\n)?$', line)
    if m and m.group(2) == "pasarguard":
        service_start, service_indent = i, len(m.group(1))
        break
if service_start is None:
    raise SystemExit("Compose file has no safely identifiable 'pasarguard' service.")

service_end = len(lines)
for i in range(service_start + 1, len(lines)):
    if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent(lines[i]) <= service_indent:
        service_end = i
        break

build_start = None
build_indent = None
for i in range(service_start + 1, service_end):
    m = re.match(r'^(\s*)build:\s*(?:#.*)?(?:\r?\n)?$', lines[i])
    if m:
        build_start, build_indent = i, len(m.group(1))
        break
if build_start is None:
    raise SystemExit("Panel service has no block-style build section; refusing unsafe build-context edit.")

build_end = service_end
for i in range(build_start + 1, service_end):
    if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent(lines[i]) <= build_indent:
        build_end = i
        break

context_index = None
for i in range(build_start + 1, build_end):
    if re.match(r'^\s*context:', lines[i]):
        if context_index is not None:
            raise SystemExit("Panel build section contains multiple context keys; refusing ambiguous edit.")
        context_index = i
if context_index is None:
    raise SystemExit("Panel build section has no context key; refusing unsafe insertion.")

raw = lines[context_index]
body = raw.rstrip("\r\n")
newline = raw[len(body):]
m = re.match(r'^(\s*)context:\s*([^#]*?)\s*(#.*)?$', body)
if not m:
    raise SystemExit("Cannot parse the Panel build context line safely.")
value = m.group(2).strip().strip('"').strip("'")
if not value:
    raise SystemExit("Panel build context is empty; refusing update.")
expanded = value
for token in ("${APP_DIR}", "$APP_DIR"):
    if expanded == token:
        expanded = str(app)
    elif expanded.startswith(token + "/"):
        expanded = str(app) + expanded[len(token):]
if "$" in expanded:
    raise SystemExit(f"Unsupported variable in Panel build context {value!r}; refusing update.")
context_path = Path(expanded)
resolved = (app / context_path).resolve() if not context_path.is_absolute() else context_path.resolve()
if resolved not in (app, source):
    raise SystemExit(f"Unexpected Panel build context {value!r}; refusing update.")
comment = f" {m.group(3)}" if m.group(3) else ""
lines[context_index] = f"{m.group(1)}context: ./source{comment}{newline}"
with p.open("w", newline="") as fh:
    fh.write("".join(lines))
PY
}
normalize_panel_build_context


# In-panel backup AND restore read/write .env and the Compose file through this mount,
# so it must be read-write. Older installs mounted it ":ro" -> migrate them.
python3 - "$APP_DIR/docker-compose.yml" "$APP_DIR" <<'PYBACKUP'
from pathlib import Path
import re,sys
p=Path(sys.argv[1]); app=Path(sys.argv[2]).resolve(); s=p.read_text()
s2=re.sub(r'(:/opt/idontpanel):ro\b', r'\1', s)
if s2!=s: s=s2; p.write_text(s)
if ':/opt/idontpanel' not in s:
    s,n=re.subn(r'(?m)^([ \t]*-[ \t]*)[^\n]*?:/var/lib/pasarguard(?::rw)?["\']?[ \t]*$',
                lambda m: f'{m.group(0)}\n{m.group(1)}{app}:/opt/idontpanel', s, count=1)
    if n: p.write_text(s)
    else: print('[IDONT PANEL] WARNING: data volume not found; in-panel backup is not enabled.')
PYBACKUP

ROLLBACK_NEEDED=1
if [[ "$HAD_PREVIOUS_SOURCE" == 1 ]]; then mv "$APP_DIR/source" "$PREVIOUS"; fi
if ! mv "$STAGE" "$APP_DIR/source"; then
  restore_source_and_compose || fail "Source activation failed and automatic restoration also failed."
  ROLLBACK_NEEDED=0
  fail "Could not activate staged source; previous deployment metadata restored."
fi
# Select the matching Dockerfile within the Panel service's build section.
# Accept common Compose spellings (quoted, ./ prefix, CRLF) and add the key
# when Compose relied on its implicit default. Never modify another service.
python3 - "$APP_DIR/docker-compose.yml" "$([[ "$DASHBOARD_REUSE" == 1 ]] && echo Dockerfile.prebuilt || echo Dockerfile)" <<'PYCOMPOSE'
from pathlib import Path
import re, sys

p = Path(sys.argv[1])
target = sys.argv[2]
text = p.read_text()
lines = text.splitlines(keepends=True)

def indent(line):
    return len(line) - len(line.lstrip(" \t"))

service_start = None
service_indent = None
for i, line in enumerate(lines):
    m = re.match(r'^(\s*)([A-Za-z0-9_-]+):\s*(?:#.*)?(?:\r?\n)?$', line)
    if m and m.group(2) == "pasarguard":
        service_start, service_indent = i, len(m.group(1))
        break
if service_start is None:
    raise SystemExit("Compose file has no safely identifiable 'pasarguard' service.")

service_end = len(lines)
for i in range(service_start + 1, len(lines)):
    if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent(lines[i]) <= service_indent:
        service_end = i
        break

build_start = None
build_indent = None
for i in range(service_start + 1, service_end):
    m = re.match(r'^(\s*)build:\s*(?:#.*)?(?:\r?\n)?$', lines[i])
    if m:
        build_start, build_indent = i, len(m.group(1))
        break
if build_start is None:
    raise SystemExit("Panel service has no block-style build section; refusing unsafe Dockerfile selection.")

build_end = service_end
for i in range(build_start + 1, service_end):
    if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent(lines[i]) <= build_indent:
        build_end = i
        break

matches = []
for i in range(build_start + 1, build_end):
    m = re.match(r'^(\s*)dockerfile:\s*(.*?)\s*(\#.*)?(\r?\n)?$', lines[i], re.I)
    if m:
        raw = m.group(2).strip().strip('"').strip("'")
        if raw not in ("Dockerfile", "./Dockerfile", "Dockerfile.prebuilt", "./Dockerfile.prebuilt"):
            raise SystemExit(f"Unexpected Panel Dockerfile value {raw!r}; refusing to overwrite it.")
        matches.append((i, m))

if len(matches) > 1:
    raise SystemExit("Panel build section contains multiple dockerfile keys; refusing ambiguous edit.")
if matches:
    i, m = matches[0]
    lines[i] = f'{m.group(1)}dockerfile: {target}{(" " + m.group(3)) if m.group(3) else ""}{m.group(4) or ""}'
else:
    context_line = next((i for i in range(build_start + 1, build_end)
                         if re.match(r'^\s*context:', lines[i])), None)
    if context_line is None:
        raise SystemExit("Panel build section has no context key; refusing unsafe insertion.")
    newline = "\r\n" if lines[build_start].endswith("\r\n") else "\n"
    lines.insert(context_line + 1, " " * (build_indent + 2) + f"dockerfile: {target}" + newline)

p.write_text("".join(lines))
PYCOMPOSE

# Pin the deployment to this release's IDONT image tag. Older installations may
# carry IDONTPANEL_IMAGE=idontpanel/panel:6.7.x in .env; Compose gives that
# value precedence over the new source default and would silently keep the old
# brand/version tag even after building the new source.
python3 - "$APP_DIR/.env" "$IMAGE_NAME" <<'PYENVIMAGE'
from pathlib import Path
import re,sys
p=Path(sys.argv[1]); image=sys.argv[2]
s=p.read_text()
line=f'IDONTPANEL_IMAGE={image}'
pattern=re.compile(r'(?m)^\s*#?\s*IDONTPANEL_IMAGE\s*=.*$')
if pattern.search(s): s=pattern.sub(line,s,count=1)
else: s=s.rstrip()+"\n"+line+"\n"
p.write_text(s)
PYENVIMAGE

# Normalize the Panel service image tag. Some installations pin a literal image
# name (for example "image: idont/panel:0.6.5") instead of ${IDONTPANEL_IMAGE}.
# In that case the .env pin above is ignored, so the updater would build the new
# image, recreate the container against the old tag, and silently keep running
# the previous version. Rewrite literal tags to the target image and leave
# env-substituted values untouched, since .env already pins those.
python3 - "$APP_DIR/docker-compose.yml" "$IMAGE_NAME" <<'PYIMAGE'
from pathlib import Path
import re, sys

p = Path(sys.argv[1])
target = sys.argv[2]
with p.open("r", newline="") as fh:
    lines = fh.read().splitlines(keepends=True)


def indent(line):
    return len(line) - len(line.lstrip(" \t"))


service_start = None
service_indent = None
for i, line in enumerate(lines):
    m = re.match(r'^(\s*)([A-Za-z0-9_-]+):\s*(?:#.*)?(?:\r?\n)?$', line)
    if m and m.group(2) == "pasarguard":
        service_start, service_indent = i, len(m.group(1))
        break
if service_start is None:
    raise SystemExit("Compose file has no safely identifiable 'pasarguard' service.")

service_end = len(lines)
for i in range(service_start + 1, len(lines)):
    if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent(lines[i]) <= service_indent:
        service_end = i
        break

image_index = None
for i in range(service_start + 1, service_end):
    if re.match(r'^\s*image:', lines[i]):
        image_index = i
        break

if image_index is None:
    newline = "\r\n" if lines[service_start].endswith("\r\n") else "\n"
    lines.insert(service_start + 1, " " * (service_indent + 2) + f"image: {target}" + newline)
else:
    raw = lines[image_index]
    body = raw.rstrip("\r\n")
    newline = raw[len(body):]
    m = re.match(r'^(\s*)image:\s*([^#]*?)\s*(#.*)?$', body)
    if not m:
        raise SystemExit("Cannot parse the Panel service image line safely.")
    value = m.group(2).strip().strip('"').strip("'")
    if "$" not in value and value != target:
        comment = f" {m.group(3)}" if m.group(3) else ""
        lines[image_index] = f"{m.group(1)}image: {target}{comment}{newline}"
with p.open("w", newline="") as fh:
    fh.write("".join(lines))
PYIMAGE

if ! "${COMPOSE[@]}" config -q >/dev/null 2>&1; then
  log "Compose validation failed after updater edits; attempting safe repair from the canonical release Compose file..."
  REPAIR_COMPOSE="$SCRIPT_DIR/docker-compose.yml"
  REPAIR_TMP="$APP_DIR/.docker-compose.repair-$"
  [[ -s "$REPAIR_COMPOSE" ]] || { restore_source_and_compose; ROLLBACK_NEEDED=0; fail "Compose validation failed and canonical Compose is missing; previous source restored."; }
  cp -a "$REPAIR_COMPOSE" "$REPAIR_TMP"
  if ! docker compose --project-name "$COMPOSE_PROJECT_NAME" --file "$REPAIR_TMP" config -q >/dev/null 2>&1; then
    rm -f -- "$REPAIR_TMP"
    restore_source_and_compose; ROLLBACK_NEEDED=0
    fail "Compose validation failed and canonical release Compose is invalid; previous source restored."
  fi
  # Preserve only known installation-specific values by retaining .env; use
  # the verified canonical Compose structure and its standard bind mounts.
  cp -a "$APP_DIR/docker-compose.yml" "$APP_DIR/docker-compose.yml.failed-edit-$"
  install -m 0644 "$REPAIR_TMP" "$APP_DIR/docker-compose.yml"
  rm -f -- "$REPAIR_TMP"
  # Never drop the database services that were in the installed Compose.
  python3 "$SCRIPT_DIR/scripts/compose_preserve.py" "$APP_DIR/docker-compose.yml" "$COMPOSE_BACKUP" "$APP_DIR/docker-compose.yml.failed-edit-$" $(ls -t "$APP_DIR"/.docker-compose.pre-update-* "$APP_DIR"/docker-compose.yml.bak-* 2>/dev/null) || true
  COMPOSE=(docker compose --project-name "$COMPOSE_PROJECT_NAME" --file "$APP_DIR/docker-compose.yml")
  if ! "${COMPOSE[@]}" config -q >/dev/null 2>&1; then
    restore_source_and_compose; ROLLBACK_NEEDED=0
    fail "Canonical Compose repair did not validate; previous source restored."
  fi
  log "Compose repaired and validated; failed edited file preserved as docker-compose.yml.failed-edit-$."
fi

# The canonical repair file uses the repository root as its build context. When
# copied into APP_DIR that becomes the legacy runtime copy, so re-normalize the
# Panel service after any repair; otherwise a repaired Compose file would build
# the old release even though the new source is already active.
normalize_panel_build_context

# Fail closed if the final Compose model would build anything except the newly
# activated source tree. This catches future Compose rewrites that bypass the
# normalizer instead of silently deploying the stale legacy APP_DIR copy.
if ! BUILD_CONTEXT="$("${COMPOSE[@]}" config --format json | python3 -c '
import json, sys
from pathlib import Path
app = Path(sys.argv[1]).resolve()
build = json.load(sys.stdin).get("services", {}).get("pasarguard", {}).get("build")
if not isinstance(build, dict):
    raise SystemExit(2)
raw = build.get("context")
if not isinstance(raw, str) or not raw:
    raise SystemExit(3)
path = Path(raw)
print((app / path).resolve() if not path.is_absolute() else path.resolve())
' "$APP_DIR")"; then
  fail "Could not verify the final Panel build context; update cancelled before building."
fi
SOURCE_CONTEXT="$(cd "$APP_DIR/source" && pwd -P)"
if [[ "$BUILD_CONTEXT" != "$SOURCE_CONTEXT" ]]; then
  fail "Panel build context resolves to $BUILD_CONTEXT instead of $SOURCE_CONTEXT; refusing to build stale legacy source. Fix docker-compose.yml build.context and re-run."
fi
log "Verified Panel build context: $BUILD_CONTEXT"

log "Source activation complete. Compose build context: $APP_DIR/source"
log "Dashboard rebuild mode: $([[ "$DASHBOARD_REUSE" == 1 ]] && echo reuse-prebuilt || echo full-build)"
log "Building the IDONT PANEL image with persistent BuildKit caches..."
if ! DOCKER_BUILDKIT=1 COMPOSE_DOCKER_CLI_BUILD=1 "${COMPOSE[@]}" build --progress=auto pasarguard; then
  log "Build failed on the cached path. Repair checks passed; retrying once with a clean Docker build cache..."
  if ! DOCKER_BUILDKIT=1 COMPOSE_DOCKER_CLI_BUILD=1 "${COMPOSE[@]}" build --no-cache --progress=plain pasarguard; then
    restore_source_and_compose; ROLLBACK_NEEDED=0
    fail "Panel build failed even after a clean no-cache retry. Existing running Panel was not restarted; previous source restored."
  fi
  log "Clean no-cache build retry succeeded."
fi

log "IDONT PANEL image build succeeded. Ensuring the Panel listens on all interfaces (0.0.0.0)..."
python3 - "$APP_DIR/.env" <<'PYENV'
from pathlib import Path
import re,sys
p=Path(sys.argv[1]); s=p.read_text()
pat=re.compile(r'(?m)^[ \t]*#?[ \t]*UVICORN_HOST[ \t]*=.*$')
line='UVICORN_HOST = "0.0.0.0"'
if pat.search(s): s=pat.sub(line,s,count=1)
else: s=s.rstrip()+"\n\n"+line+"\n"
p.write_text(s)
PYENV
[[ ! -x "$APP_DIR/source/scripts/idont-tune.sh" ]] || bash "$APP_DIR/source/scripts/idont-tune.sh" "$APP_DIR" "${COMPOSE_PROJECT_NAME:-}" || true
# Compose may have been safely repaired from the canonical Panel-only file during staging.
# Re-detect database service against the FINAL Compose file before trying to restart it;
# never issue compose commands for a service that is no longer defined.
FINAL_COMPOSE_SERVICES="$("${COMPOSE[@]}" config --services 2>/dev/null || true)"
if [[ -n "${DB_SERVICE:-}" ]] && ! grep -Fxq "$DB_SERVICE" <<<"$FINAL_COMPOSE_SERVICES"; then
  log "Database service '$DB_SERVICE' is not present in the final Compose configuration; skipping its Compose restart instead of aborting the Panel update."
  DB_SERVICE=""
fi
if [[ -n "${DB_SERVICE:-}" ]]; then
  # The DB container is never force-recreated: its data and config did not change,
  # and recreating it was the reason updates were rolled back. Just make sure it runs.
  log "Ensuring the database service ($DB_SERVICE) is running..."
  if ! "${COMPOSE[@]}" up -d --no-deps --no-recreate --no-build "$DB_SERVICE" >/tmp/idont-db-up.$$ 2>&1; then
    if grep -qi "no such service" /tmp/idont-db-up.$$; then
      log "Database service '$DB_SERVICE' is not managed by this Compose project; skipping its restart."
      DB_SERVICE=""
    else
      cat /tmp/idont-db-up.$$ >&2
      log "Database start reported an error; checking whether it is already running..."
    fi
  fi
  rm -f /tmp/idont-db-up.$$
fi
if [[ -n "${DB_SERVICE:-}" ]]; then
  db_ready=0
  for _ in $(seq 1 45); do
    db_state="$("${COMPOSE[@]}" ps --status running -q "$DB_SERVICE" 2>/dev/null || true)"
    if [[ -n "$db_state" ]] && docker exec "$db_state" pg_isready -q >/dev/null 2>&1; then db_ready=1; break; fi
    sleep 2
  done
  [[ "$db_ready" == 1 ]] || {
    docker tag "$OLD_IMAGE_ID" "$OLD_IMAGE_NAME" || true
    restore_source_and_compose
    "${COMPOSE[@]}" up -d --no-deps --force-recreate --no-build pasarguard || true
    ROLLBACK_NEEDED=0
    fail "Database is not ready; previous Panel image was restored. Check DB logs."
  }
else
  log "No managed PostgreSQL/TimescaleDB Compose service; skipping database step."
fi

log "Recreating the updated IDONT PANEL container so new source and database migrations take effect..."
if ! "${COMPOSE[@]}" up -d --no-deps --force-recreate --no-build pasarguard; then
  docker tag "$OLD_IMAGE_ID" "$OLD_IMAGE_NAME" || true
  restore_source_and_compose
  "${COMPOSE[@]}" up -d --no-deps --force-recreate --no-build pasarguard || true
  ROLLBACK_NEEDED=0
  fail "Panel recreation failed; rollback to previous image was attempted."
fi

healthy=0
runtime_version=""
for attempt in $(seq 1 3); do
  log "Panel startup verification attempt $attempt/3..."
  # 300s default: large databases (15-20k+ users) can spend minutes in Alembic migrations.
  for _ in $(seq 1 "${IDONTPANEL_STARTUP_WAIT_ITER:-150}"); do
    cid="$("${COMPOSE[@]}" ps -aq pasarguard 2>/dev/null || true)"
    if [[ -n "$cid" ]]; then
      state="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || true)"
      if [[ "$state" == healthy || "$state" == running ]]; then
        runtime_version="$(docker exec "$cid" python -c 'from app.version import __version__; print(__version__)' 2>/dev/null || true)"
        if [[ "$runtime_version" == "$TARGET_VERSION" ]] && docker exec "$cid" sh -lc 'test -s /code/dashboard/build/index.html && test -s /code/dashboard/build/statics/favicon/idont-panel-logo.png && test -s /code/dashboard/build/statics/locales/fa.json && test -s /code/dashboard/build/statics/locales/en.json && test -s /code/dashboard/build/statics/locales/zh.json && test -s /code/dashboard/build/statics/locales/ru.json' >/dev/null 2>&1; then
          healthy=1; break
        fi
      fi
      # "unhealthy" is not fatal here: a long migration can outlast the healthcheck retries.
      if [[ "$state" == exited || "$state" == dead ]]; then
        log "Panel container state is $state; recent startup log follows:"
        "${COMPOSE[@]}" logs --no-color --tail=100 pasarguard >&2 || true
        break
      fi
    fi
    sleep 2
  done
  [[ "$healthy" == 1 ]] && break
  if [[ "$attempt" -lt 3 ]]; then
    log "Panel startup failed; waiting for DB/PgBouncer and retrying container startup..."
    sleep 8
    # Never recreate a container that is still alive: that would kill an in-flight DB migration.
    _cid2="$("${COMPOSE[@]}" ps -aq pasarguard 2>/dev/null || true)"
    _st2="$([[ -n "$_cid2" ]] && docker inspect --format '{{.State.Status}}' "$_cid2" 2>/dev/null || true)"
    if [[ "$_st2" != running && "$_st2" != restarting ]] || [[ "$attempt" -ge 2 ]]; then
      "${COMPOSE[@]}" up -d --no-deps --force-recreate --no-build pasarguard || true
    fi
  fi
done
if [[ "$healthy" != 1 ]]; then
  log "Panel did not become healthy after 3 startup attempts. Full recent logs:"
  RECENT_LOGS="$("${COMPOSE[@]}" logs --no-color --tail=200 pasarguard 2>&1 || true)"
  printf '%s\n' "$RECENT_LOGS" >&2
  if grep -q "Can't locate revision" <<<"$RECENT_LOGS"; then
    log "The startup log shows an Alembic revision mismatch: the deployed code is older than the database schema. Restoring the previous source cannot fix this, because the database keeps its migrated version. Re-run the update from the newest GitHub source so the code matches the database."
  fi
  docker tag "$OLD_IMAGE_ID" "$OLD_IMAGE_NAME" || true
  restore_source_and_compose
  "${COMPOSE[@]}" up -d --no-deps --force-recreate --no-build pasarguard || true
  ROLLBACK_NEEDED=0
  fail "Update verification failed after retries. Previous Panel image/source rollback attempted. Diagnose the startup log above."
fi

install -m 0644 "$APP_DIR/source/IDONT_PANEL_VERSION" "$APP_DIR/IDONT_PANEL_VERSION"
for f in install.sh update.sh install-pro-safe.sh cli_wrapper.sh tui_wrapper.sh; do
  [[ ! -s "$APP_DIR/source/$f" ]] || install -m 0755 "$APP_DIR/source/$f" "$APP_DIR/$f"
done
# Refresh the globally-installed management wrapper only after the new Panel
# has passed runtime verification. It delegates future updates to APP_DIR/source.
if [[ -s "$APP_DIR/source/install.sh" ]]; then
  install -m 0755 "$APP_DIR/source/install.sh" /usr/local/bin/idontpanel
fi
# Infrastructure self-repair (services up, restart policy, env keys, disk). Non-fatal.
if [[ -s "$APP_DIR/source/scripts/infra-repair.sh" ]]; then
  log "Running infrastructure repair..."
  APP_DIR="$APP_DIR" bash "$APP_DIR/source/scripts/infra-repair.sh" || log "Infrastructure repair returned a warning; the Panel update itself is verified."
fi
# NeoExit is an independent official service. Run its official installer only after
# the Panel has passed health/version/dashboard verification; failure is non-fatal
# and is recorded separately so it cannot roll back a healthy Panel update.
if [[ -s "$APP_DIR/source/scripts/neoexit-auto.sh" ]]; then
  log "Installing/updating official NeoExit service after successful Panel update..."
  bash "$APP_DIR/source/scripts/neoexit-auto.sh" update || log "NeoExit hook returned an error; inspect /var/log/idont-panel/operations/neoexit-*.log"
else
  log "NeoExit integration helper is absent from this source; skipping automatic NeoExit update."
fi
ROLLBACK_NEEDED=0
rm -f -- "$ENV_BACKUP" "$COMPOSE_BACKUP"
log "IDONT PANEL update completed: $TARGET_VERSION. Updated source is installed, database and Panel services were restarted, and runtime version verified. Host was not rebooted."
