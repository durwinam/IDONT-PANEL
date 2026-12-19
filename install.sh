#!/usr/bin/env bash
set -Eeuo pipefail
ORIGINAL_ARGS=("$@")

# The extracted ZIP is a complete, self-contained installation source.
# GitHub synchronization is optional for normal install/update and is always
# skipped for Clean Install (which must use the exact bundled ZIP source).
readonly IDONT_GITHUB_REPO="https://github.com/durwinam/IDONT-PANEL"
IDONT_GITHUB_ARCHIVE="https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main"
_idont_latest_release_archive() {
  # Updates always use the current main branch so fixes are not trapped behind an older Release tag.
  # Fresh installs may still use the latest published Release, falling back to main.
  local mode="${1:-install}" base="https://github.com/durwinam/IDONT-PANEL" url tag
  if [[ "$mode" == "update" ]]; then
    echo "https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main"
    return 0
  fi
  url="$(curl -fsSL -o /dev/null -w '%{url_effective}' --connect-timeout 10 --max-time 30 "$base/releases/latest" 2>/dev/null || true)"
  tag="${url##*/}"
  if [[ "$url" == */releases/tag/* && -n "$tag" ]]; then
    echo "https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/tags/$tag"
  else
    echo "https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main"
  fi
}
_sync_panel_source_from_github() {
  [[ "${IDONTPANEL_GITHUB_SYNCED:-0}" == "1" ]] && return 0
  if [[ "${1:-install}" != "update" && "${IDONTPANEL_USE_GITHUB:-1}" == "0" ]]; then return 0; fi # Plain update always uses GitHub; local install can opt out.
  # A stale local-source environment flag must never silently disable the normal updater.
  # Explicit --local-source remains available, but plain "update" always checks GitHub.
  if [[ "${1:-install}" != "update" && "${IDONTPANEL_LOCAL_SOURCE:-0}" == "1" ]]; then
    echo "[IDONT PANEL] Using the extracted ZIP source; GitHub is not required."
    return 0
  fi
  local arg
  for arg in "${ORIGINAL_ARGS[@]}"; do
    if [[ "$arg" == "--local-source" ]]; then export IDONTPANEL_LOCAL_SOURCE=1; return 0; fi
    if [[ "$arg" == "--clean-install" ]]; then
      echo "[IDONT PANEL] Clean Install uses the bundled ZIP source; skipping GitHub checks and Release requirements."
      return 0
    fi
  done
  case "${1:-install}" in install|update|'') ;; *) return 0 ;; esac
  command -v curl >/dev/null 2>&1 || { if [[ "${1:-install}" == "update" ]]; then echo "[IDONT PANEL] curl is required to fetch the latest update; nothing was changed." >&2; return 1; fi; echo "[IDONT PANEL] curl unavailable; using the extracted source package."; return 0; }
  command -v tar >/dev/null 2>&1 || { if [[ "${1:-install}" == "update" ]]; then echo "[IDONT PANEL] tar is required to verify the latest update source; nothing was changed." >&2; return 1; fi; echo "[IDONT PANEL] tar unavailable; using the extracted source package."; return 0; }
  local tmp archive candidate
  tmp="$(mktemp -d /tmp/idontpanel-github-source.XXXXXX)"
  archive="$tmp/source.tar.gz"
  IDONT_GITHUB_ARCHIVE="$(_idont_latest_release_archive "${1:-install}")"
  if [[ "${1:-install}" == "update" ]]; then
    echo "[IDONT PANEL] Update source pinned to the current GitHub main branch: ${IDONT_GITHUB_REPO}"
  else
    echo "[IDONT PANEL] Checking the latest source on ${IDONT_GITHUB_REPO} (Release, fallback main)..."
  fi
  if ! curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 180 "$IDONT_GITHUB_ARCHIVE" -o "$archive"; then
    rm -rf -- "$tmp"
    if [[ "${IDONTPANEL_REQUIRE_GITHUB:-0}" == "1" || "${1:-install}" == "update" ]]; then echo "[IDONT PANEL] GitHub source check failed; refusing to update from a possibly outdated local source. Nothing was changed." >&2; return 1; fi
    echo "[IDONT PANEL] GitHub is unavailable; continuing with the extracted source package. Set IDONTPANEL_REQUIRE_GITHUB=1 to require GitHub." >&2
    return 0
  fi
  if ! tar -xzf "$archive" -C "$tmp"; then
    rm -rf -- "$tmp"
    echo "[IDONT PANEL] GitHub archive is invalid; refusing to execute it." >&2
    return 1
  fi
  candidate="$(find "$tmp" -mindepth 1 -maxdepth 2 -type f -name IDONT_PANEL_VERSION -printf '%h\n' | head -n1)"
  if [[ -z "$candidate" || ! -s "$candidate/install.sh" || ! -s "$candidate/update.sh" || ! -s "$candidate/Dockerfile" || ! -s "$candidate/uv.lock" || ! -s "$candidate/dashboard/package.json" || ! -s "$candidate/app/version.py" || ! -s "$candidate/app/models/__init__.py" || ! -s "$candidate/app/models/stats.py" || ! -s "$candidate/app/models/admin.py" ]]; then
    rm -rf -- "$tmp"
    if [[ "${IDONTPANEL_REQUIRE_GITHUB:-0}" == "1" || "${1:-install}" == "update" ]]; then echo "[IDONT PANEL] ${IDONT_GITHUB_REPO} does not yet contain a complete Panel source tree. Update cancelled; publish the complete source first." >&2; return 1; fi
    echo "[IDONT PANEL] GitHub repository does not yet contain a complete Panel source tree; using the extracted ZIP source. Publish the full source to enable automatic GitHub updates." >&2
    return 0
  fi
  local self="${BASH_SOURCE[0]:-}" mine="" remote
  [[ -z "$self" || ! -f "$(dirname -- "$self")/IDONT_PANEL_VERSION" ]] || mine="$(tr -d '\r\n' < "$(dirname -- "$self")/IDONT_PANEL_VERSION")"
  remote="$(tr -d '\r\n' < "$candidate/IDONT_PANEL_VERSION")"
  if [[ -n "$mine" && "$mine" != "$remote" && "$(printf '%s\n%s\n' "$mine" "$remote" | sort -V | tail -n1)" == "$mine" ]]; then
    echo "[IDONT PANEL] GitHub ($remote) is older than this source ($mine); using the local source."
    rm -rf -- "$tmp"; return 0
  fi
  echo "[IDONT PANEL] Using GitHub source version $(tr -d '\r\n' < "$candidate/IDONT_PANEL_VERSION")."
  export IDONTPANEL_GITHUB_SYNCED=1
  exec bash "$candidate/install.sh" "${ORIGINAL_ARGS[@]}"
}
_sync_panel_source_from_github "${ORIGINAL_ARGS[0]:-install}"

# IDONT PANEL is driven by the official PasarGuard installer. This bootstrap
# pins the upstream installer/libs and applies a small, checked Pro adaptation.
readonly PG_SCRIPTS_COMMIT="95845c7638dd02f59cbc88443424cf56f428c071"
readonly PG_SCRIPTS_RAW="https://raw.githubusercontent.com/PasarGuard/scripts/${PG_SCRIPTS_COMMIT}"
readonly CACHE_DIR="/usr/local/lib/idontpanel-scripts"
readonly APP_NAME="idontpanel"
APP_DIR="${APP_DIR:-/opt/idontpanel}"
DATA_DIR="${DATA_DIR:-/var/lib/idontpanel}"
# Adopt the previous default location when upgrading an existing installation.
if [[ "$APP_DIR" == /opt/idontpanel && ! -e "$APP_DIR" && -d /opt/pasarguardpro ]]; then APP_DIR=/opt/pasarguardpro; fi
if [[ "$DATA_DIR" == /var/lib/idontpanel && ! -e "$DATA_DIR" && -d /var/lib/pasarguardpro ]]; then DATA_DIR=/var/lib/pasarguardpro; fi
PANEL_PORT="${PANEL_PORT:-}"
SUBSCRIPTION_PORT="${IDONTPANEL_SUBSCRIPTION_PORT:-}"
PACKAGE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-.}")" && pwd)"

run_neoexit_auto_install() {
  local mode="${1:-install}" helper="${PACKAGE_DIR}/scripts/neoexit-auto.sh"
  [[ -s "$helper" ]] || { echo "[IDONT PANEL] NeoExit integration helper is absent; skipping."; return 0; }
  echo "[IDONT PANEL] Installing/updating the official NeoExit service on this Panel host..."
  bash "$helper" "$mode" || echo "[IDONT PANEL] NeoExit setup reported a non-fatal error; inspect /var/log/idont-panel/operations/neoexit-*.log." >&2
}
WRAPPER_PATH="$(realpath -m -- "${BASH_SOURCE[0]:-./install.sh}")"
SOURCE_DIR=""
ARGS=()
DATABASE_SELECTED=0
DATABASE_TYPE=""
CLEAN_INSTALL=false

apt_lists_are_fresh(){
  local newest=0 now max_age="${IDONT_APT_METADATA_MAX_AGE_MINUTES:-240}"
  [[ -d /var/lib/apt/lists ]] || return 1
  now="$(date +%s)"
  while IFS= read -r -d '' file; do
    local mtime
    mtime="$(stat -c %Y "$file" 2>/dev/null || echo 0)"
    (( mtime > newest )) && newest="$mtime"
  done < <(find /var/lib/apt/lists -maxdepth 1 -type f ! -name lock -print0 2>/dev/null)
  (( newest > 0 && now - newest <= max_age * 60 ))
}
apt_optional_refresh(){
  apt_lists_are_fresh && { echo "[IDONT PANEL] APT repository lists are fresh; skipping apt-get update."; return 0; }
  local answer
  if [[ -t 0 ]]; then
    read -r -p "APT repository metadata is missing or older than four hours. Run 'apt-get update'? [y/N] " answer
    [[ "$answer" =~ ^[Yy]$ ]] || { echo "[IDONT PANEL] APT refresh skipped; installation will continue."; return 0; }
  else
    echo "[IDONT PANEL] No interactive terminal; skipping optional APT refresh."
    return 0
  fi
  if apt-get update; then
    install -d -m 0755 /var/lib/idontpanel-install
    touch /var/lib/idontpanel-install/apt-update.stamp
  else
    echo "[IDONT PANEL] APT refresh failed; continuing with existing package metadata."
  fi
}
apt_optional_install(){
  local -a packages=("$@")
  DEBIAN_FRONTEND=noninteractive apt-get install -y "${packages[@]}" && return 0
  echo "[IDONT PANEL] Package installation failed with current APT metadata."
  if [[ -t 0 ]]; then
    local answer
    read -r -p "Run apt-get update and retry installing ${packages[*]}? [y/N] " answer
    if [[ "$answer" =~ ^[Yy]$ ]]; then
      apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y "${packages[@]}" && { install -d -m 0755 /var/lib/idontpanel-install; touch /var/lib/idontpanel-install/apt-update.stamp; return 0; }
    fi
  fi
  return 1
}

usage() {
  cat <<'HELP'
IDONT PANEL - official PasarGuard installation experience

Usage:
  sudo bash install.sh [official PasarGuard install options]
  sudo bash install.sh --clean-install [--yes] [--database sqlite|mysql|mariadb|postgresql|timescaledb]
  sudo idontpanel [up|down|restart|status|logs|cli|tui|install|update|uninstall|help]

Official installer options are preserved, including:
  --database mysql|mariadb|postgresql|timescaledb
  --ssl | --no-ssl | --ssl-domain DOMAIN | --ssl-ip ADDRESS | --ssl-http-port PORT
  --port PORT --subscription-port PORT (optional second TCP entry point)
The Pro source version is fixed by IDONT_PANEL_VERSION in this ZIP.

IDONT PANEL path overrides:
  --app-dir PATH   --data-dir PATH   --source-dir PATH   --port PORT
  --clean-install  Destructively remove this Panel install and data, then install from zero (always uses this ZIP)
  --local-source   Do not check GitHub; use only the source extracted from this ZIP
HELP
}

while (($#)); do
  case "$1" in
    --clean-install) CLEAN_INSTALL=true; shift ;;
    --local-source) export IDONTPANEL_LOCAL_SOURCE=1; shift ;;
    --database)
      [[ $# -ge 2 ]] || { echo "--database needs a value" >&2; exit 2; }
      DATABASE_TYPE="${2,,}"
      case "$DATABASE_TYPE" in
        sqlite) ;;
        mysql|mariadb|postgresql|timescaledb) ARGS+=(--database "$DATABASE_TYPE") ;;
        *) echo "Unsupported database: $2" >&2; exit 2 ;;
      esac
      DATABASE_SELECTED=1
      shift 2
      ;;
    --version|--dev|--pre-release) echo "The Pro source version is fixed by IDONT_PANEL_VERSION in this ZIP; use the matching Pro ZIP to change versions." >&2; exit 2 ;;
    --app-dir) [[ $# -ge 2 ]] || { echo "--app-dir needs a path" >&2; exit 2; }; APP_DIR="$2"; shift 2 ;;
    --data-dir) [[ $# -ge 2 ]] || { echo "--data-dir needs a path" >&2; exit 2; }; DATA_DIR="$2"; shift 2 ;;
    --source-dir) [[ $# -ge 2 ]] || { echo "--source-dir needs a path" >&2; exit 2; }; SOURCE_DIR="$2"; shift 2 ;;
    --port) [[ $# -ge 2 ]] || { echo "--port needs a value" >&2; exit 2; }; PANEL_PORT="$2"; shift 2 ;;
    --subscription-port) [[ $# -ge 2 ]] || { echo "--subscription-port needs a value" >&2; exit 2; }; SUBSCRIPTION_PORT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) ARGS+=("$1"); shift ;;
  esac
done
if [[ "${ARGS[0]:-install}" != "update" ]] && [[ " ${ARGS[*]} " == *" --yes "* || " ${ARGS[*]} " == *" -y "* ]] && [[ "$DATABASE_SELECTED" != 1 ]]; then
  echo "Non-interactive Panel installation requires --database sqlite|mysql|mariadb|postgresql|timescaledb" >&2
  exit 2
fi

if ((${#ARGS[@]} == 0)); then
  if [[ "$WRAPPER_PATH" == /usr/local/bin/idontpanel ]]; then ARGS=(help); else ARGS=(install); fi
else
  case "${ARGS[0]}" in
    install|update|uninstall|up|down|restart|status|logs|cli|tui|help|version|backup|restore) ;;
    *) ARGS=(install "${ARGS[@]}") ;;
  esac
fi

[[ "$APP_DIR" = /* && "$DATA_DIR" = /* ]] || { echo "APP_DIR and DATA_DIR must be absolute paths" >&2; exit 2; }
[[ "$APP_DIR" != *[[:space:]]* && "$DATA_DIR" != *[[:space:]]* ]] || { echo "APP_DIR and DATA_DIR must not contain whitespace" >&2; exit 2; }
APP_DIR="$(realpath -m -- "$APP_DIR")"
DATA_DIR="$(realpath -m -- "$DATA_DIR")"

# Explicit destructive clean install. This is intentionally separate from the
# normal install/update path, which preserves .env and persistent data.
if [[ "$CLEAN_INSTALL" == true ]]; then
  # Validate the local ZIP completely before asking for destructive consent.
  # This prevents an incomplete extraction from deleting an existing install.
  SAFE_SOURCE_DIR="${SOURCE_DIR:-$PACKAGE_DIR}"
  [[ -s "$SAFE_SOURCE_DIR/install-pro-safe.sh" && -s "$SAFE_SOURCE_DIR/pyproject.toml" && -s "$SAFE_SOURCE_DIR/Dockerfile" && -s "$SAFE_SOURCE_DIR/pasarguard-cli.py" && -s "$SAFE_SOURCE_DIR/uv.lock" && -s "$SAFE_SOURCE_DIR/dashboard/package.json" && -s "$SAFE_SOURCE_DIR/app/version.py" && -s "$SAFE_SOURCE_DIR/app/models/__init__.py" && -s "$SAFE_SOURCE_DIR/app/models/stats.py" && -s "$SAFE_SOURCE_DIR/app/models/admin.py" && -s "$SAFE_SOURCE_DIR/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py" && -s "$SAFE_SOURCE_DIR/scripts/acme-issue-guard.sh" ]] || {
    echo "[IDONT PANEL] The extracted ZIP source is incomplete. No existing data has been touched." >&2
    echo "[IDONT PANEL] Required: install-pro-safe.sh, pyproject.toml, Dockerfile, pasarguard-cli.py, uv.lock, dashboard/package.json, app/version.py, app/models/__init__.py, app/models/stats.py, migration 1a9c7e4d2b60 and scripts/acme-issue-guard.sh." >&2
    exit 1
  }
  if [[ "$EUID" -ne 0 ]]; then
    command -v sudo >/dev/null 2>&1 || { echo "Run as root or use sudo." >&2; exit 1; }
    exec sudo -E env APP_DIR="$APP_DIR" DATA_DIR="$DATA_DIR" bash "$WRAPPER_PATH" "${ORIGINAL_ARGS[@]}"
  fi
  [[ "$APP_DIR" != "/" && "$DATA_DIR" != "/" && "$APP_DIR" != "$DATA_DIR" ]] || { echo "Refusing unsafe clean-install paths." >&2; exit 2; }
  [[ "$APP_DIR" == /opt/* && "$DATA_DIR" == /var/lib/* ]] || { echo "For safety, clean install paths must be under /opt and /var/lib." >&2; exit 2; }
  case "$APP_DIR/" in "$DATA_DIR/"*) echo "APP_DIR and DATA_DIR overlap; refusing clean install." >&2; exit 2 ;; esac
  case "$DATA_DIR/" in "$APP_DIR/"*) echo "APP_DIR and DATA_DIR overlap; refusing clean install." >&2; exit 2 ;; esac
  if [[ "${IDONT_PANEL_CLEAN_CONFIRMED:-0}" != "1" && " ${ARGS[*]} " != *" --yes "* && " ${ARGS[*]} " != *" -y "* ]]; then
    echo "WARNING: CLEAN INSTALL permanently deletes Panel .env, database, users, settings, certificates stored in Panel data, and all Panel persistent files."
    read -r -p 'Type CLEAN to permanently erase this Panel installation: ' CLEAN_CONFIRM
    [[ "$CLEAN_CONFIRM" == CLEAN ]] || { echo "Clean install cancelled; no files were removed." >&2; exit 1; }
  else
    echo "[WARNING] --clean-install --yes explicitly authorizes permanent Panel data deletion."
  fi
  # Do not erase anything yet. The safe installer first collects and validates
  # the database, listener and TLS choices; it performs the destructive reset
  # only after the operator confirms the complete installation plan.
  echo "[IDONT PANEL] Clean-install mode selected. Database, address and TLS choices will be requested before any data is erased."
  SAFE_INSTALLER="$SAFE_SOURCE_DIR/install-pro-safe.sh"
  SAFE_ARGS=("${ARGS[@]:1}")
  if [[ "$DATABASE_TYPE" == "sqlite" ]]; then SAFE_ARGS+=(--database sqlite); fi
  SAFE_ARGS+=(--clean-install --app-dir "$APP_DIR" --data-dir "$DATA_DIR" --source-dir "$SAFE_SOURCE_DIR")
  if [[ -n "$PANEL_PORT" ]]; then SAFE_ARGS+=(--port "$PANEL_PORT"); fi
  if [[ -n "$SUBSCRIPTION_PORT" ]]; then SAFE_ARGS+=(--subscription-port "$SUBSCRIPTION_PORT"); fi
  # --yes authorizes the destructive clean reset only. It MUST NOT suppress
  # the official-style installation-method wizard (SSL/domain/IP/custom/no-SSL).
  # The wizard needs a persistent TTY, so run the whole operation in tmux:
  # closing SSH detaches the client while the tmux server and installer continue.
  export IDONTPANEL_FORCE_LOCAL_BUILD=1
  if [[ "${IDONT_PANEL_BACKGROUND_WORKER:-0}" != 1 ]]; then
    [[ -t 0 && -t 1 ]] || { echo "[IDONT PANEL] Clean install needs an interactive terminal for the installation-method wizard." >&2; exit 1; }
    if ! command -v tmux >/dev/null 2>&1; then
      if command -v apt-get >/dev/null 2>&1; then
        apt_optional_refresh
        apt_optional_install tmux || { echo "[IDONT PANEL] Could not install tmux; persistent interactive installation cannot continue." >&2; exit 1; }
      elif command -v dnf >/dev/null 2>&1; then
        dnf install -y tmux
      elif command -v yum >/dev/null 2>&1; then
        yum install -y tmux
      else
        echo "[IDONT PANEL] tmux is required to keep the interactive installer alive after SSH disconnect." >&2
        exit 1
      fi
    fi
    command -v tmux >/dev/null 2>&1 || { echo "[IDONT PANEL] Could not install tmux; refusing to start a non-persistent interactive install." >&2; exit 1; }
    install -d -m 0755 /run/lock /var/log/idont-panel/operations /run/idont-panel
    LOG_FILE="/var/log/idont-panel/operations/clean-install-$(date -u +%Y%m%dT%H%M%SZ)-$$.log"
    SESSION="idont-panel-install-$(date -u +%H%M%S)-$$"
    WORKER_SCRIPT="/run/idont-panel/${SESSION}.sh"
    {
      printf '%s\n' '#!/usr/bin/env bash' 'set -Eeuo pipefail' \
        'exec 9>/run/lock/idont-panel-operation.lock' \
        'flock -n 9 || { echo "[IDONT PANEL] Another install/update operation is already running."; exit 1; }' \
        'export IDONT_PANEL_BACKGROUND_WORKER=1' \
        'export IDONT_PANEL_CLEAN_CONFIRMED=1' \
        'set +e'
      printf 'LOG_FILE=%q\n' "$LOG_FILE"
      printf 'WRAPPER_PATH=%q\n' "$WRAPPER_PATH"
      printf 'ORIGINAL_ARGS=('; printf ' %q' "${ORIGINAL_ARGS[@]}"; printf ' )\n'
      cat <<'WORKER'
{
  echo "[IDONT PANEL] Persistent clean-install worker started."
  bash "$WRAPPER_PATH" "${ORIGINAL_ARGS[@]}"
} 2>&1 | tee -a "$LOG_FILE"
RESULT=${PIPESTATUS[0]}
if (( RESULT == 0 )); then
  echo "[IDONT PANEL] Clean installation completed successfully." | tee -a "$LOG_FILE"
else
  echo "[IDONT PANEL] Clean installation stopped with error code $RESULT." | tee -a "$LOG_FILE"
fi
rm -f -- "${BASH_SOURCE[0]}"
exit "$RESULT"
WORKER
    } > "$WORKER_SCRIPT"
    chmod 0700 "$WORKER_SCRIPT"
    tmux new-session -d -s "$SESSION" "bash $(printf '%q' "$WORKER_SCRIPT")" || { rm -f "$WORKER_SCRIPT"; echo "[IDONT PANEL] Could not create persistent tmux session." >&2; exit 1; }
    echo "[IDONT PANEL] Interactive clean installation started in persistent session: $SESSION"
    echo "[IDONT PANEL] The installation-method wizard is preserved. Closing SSH will NOT stop installation."
    echo "[IDONT PANEL] Reattach: tmux attach -t '$SESSION'"
    echo "[IDONT PANEL] Log: $LOG_FILE"
    echo "[IDONT PANEL] Follow: tail -f '$LOG_FILE'"
    exec tmux attach-session -t "$SESSION"
  fi
  exec bash "$SAFE_INSTALLER" "${SAFE_ARGS[@]}"
fi
if [[ -z "$SUBSCRIPTION_PORT" && -s "$APP_DIR/.env" ]]; then
  SUBSCRIPTION_PORT="$(sed -nE 's/^[[:space:]]*IDONTPANEL_SUBSCRIPTION_PORT[[:space:]]*=[[:space:]]*"?([0-9]+)"?.*$/\1/p' "$APP_DIR/.env" | tail -n1)"
fi
if [[ -n "$SUBSCRIPTION_PORT" ]]; then
  [[ "$SUBSCRIPTION_PORT" =~ ^[0-9]+$ ]] && (( SUBSCRIPTION_PORT >= 1 && SUBSCRIPTION_PORT <= 65535 )) || { echo "Invalid secondary subscription port: $SUBSCRIPTION_PORT" >&2; exit 2; }
  PRIMARY_PORT_FROM_ENV="$(sed -nE 's/^[[:space:]]*UVICORN_PORT[[:space:]]*=[[:space:]]*"?([0-9]+)"?.*$/\1/p' "$APP_DIR/.env" 2>/dev/null | tail -n1)"
  PRIMARY_PORT_FROM_ENV="${PRIMARY_PORT_FROM_ENV:-${PANEL_PORT:-8000}}"
  [[ "$SUBSCRIPTION_PORT" != "$PRIMARY_PORT_FROM_ENV" ]] || { echo "Secondary subscription port must differ from UVICORN_PORT ($PRIMARY_PORT_FROM_ENV)." >&2; exit 2; }
fi
[[ "$APP_DIR" != "/opt/pasarguard" && "$DATA_DIR" != "/var/lib/pasarguard" ]] || {
  echo "IDONT PANEL cannot reuse the original PasarGuard default paths. Keep /opt/pasarguard and /var/lib/pasarguard separate." >&2
  exit 2
}
if [[ -n "$PANEL_PORT" ]]; then
  [[ "$PANEL_PORT" =~ ^[0-9]+$ ]] && (( PANEL_PORT >= 1 && PANEL_PORT <= 65535 )) || { echo "Invalid panel port: $PANEL_PORT" >&2; exit 2; }
fi
if [[ -n "$SUBSCRIPTION_PORT" ]]; then
  [[ "$SUBSCRIPTION_PORT" =~ ^[0-9]+$ ]] && (( SUBSCRIPTION_PORT >= 1 && SUBSCRIPTION_PORT <= 65535 )) || { echo "Invalid secondary subscription port: $SUBSCRIPTION_PORT" >&2; exit 2; }
  [[ -z "$PANEL_PORT" || "$SUBSCRIPTION_PORT" != "$PANEL_PORT" ]] || { echo "Panel port and secondary subscription port must differ." >&2; exit 2; }
fi

# Existing installations use the data-preserving Pro migration/upgrade path
# when the user explicitly requests another install. Management commands still
# use the upstream CLI engine below.
SUBCOMMAND="${ARGS[0]:-install}"
SAFE_INSTALLER="${PACKAGE_DIR}/install-pro-safe.sh"
if [[ ! -f "$SAFE_INSTALLER" && -f "${APP_DIR}/source/install-pro-safe.sh" ]]; then
  SAFE_INSTALLER="${APP_DIR}/source/install-pro-safe.sh"
elif [[ ! -f "$SAFE_INSTALLER" && -f "${APP_DIR}/install-pro-safe.sh" ]]; then
  SAFE_INSTALLER="${APP_DIR}/install-pro-safe.sh"
fi
if [[ -d "$APP_DIR" ]] && find "$APP_DIR" -mindepth 1 -maxdepth 1 -print -quit | grep -q . && \
   { [[ "$SUBCOMMAND" == "install" ]] || { [[ "$SUBCOMMAND" == "update" ]] && [[ ! -f "$APP_DIR/source/Dockerfile" ]]; }; }; then
  [[ -f "$SAFE_INSTALLER" ]] || { echo "Existing application state found at $APP_DIR, but the safe Pro migration installer is unavailable. Refusing to overwrite it." >&2; exit 1; }
  install -m 0755 "$WRAPPER_PATH" /usr/local/bin/idontpanel
  SAFE_ARGS=("${ARGS[@]:1}")
  if [[ "$DATABASE_TYPE" == "sqlite" ]]; then SAFE_ARGS+=(--database sqlite); fi
  SAFE_SOURCE_DIR="${SOURCE_DIR:-$PACKAGE_DIR}"
  SAFE_ARGS+=(--app-dir "$APP_DIR" --data-dir "$DATA_DIR" --source-dir "$SAFE_SOURCE_DIR")
  if [[ -n "$PANEL_PORT" ]]; then SAFE_ARGS+=(--port "$PANEL_PORT"); fi
  if [[ -n "$SUBSCRIPTION_PORT" ]]; then SAFE_ARGS+=(--subscription-port "$SUBSCRIPTION_PORT"); fi
  exec bash "$SAFE_INSTALLER" "${SAFE_ARGS[@]}"
fi

# The globally installed command uses the source tree preserved at first install.
if [[ "$WRAPPER_PATH" == /usr/local/bin/idontpanel ]]; then
  if [[ -f "$APP_DIR/source/Dockerfile" ]]; then SOURCE_DIR="$APP_DIR/source"; else SOURCE_DIR="$APP_DIR"; fi
elif [[ -n "$SOURCE_DIR" ]]; then
  SOURCE_DIR="$(realpath -- "$SOURCE_DIR")"
else
  SOURCE_DIR="$PACKAGE_DIR"
fi
[[ -f "$SOURCE_DIR/Dockerfile" && -f "$SOURCE_DIR/.env.example" && -f "$SOURCE_DIR/pyproject.toml" ]] || {
  echo "IDONT PANEL source bundle is incomplete: $SOURCE_DIR" >&2; exit 1;
}
[[ -f "$SOURCE_DIR/scripts/acme-issue-guard.sh" ]] || { echo "Missing Pro ACME safety helper in source bundle." >&2; exit 1; }

# Elevate before creating cache/temp files so the wrapper has one predictable
# owner and its temporary directory is always cleaned up.
if [[ "$EUID" -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || { echo "Root privileges required; run with sudo." >&2; exit 1; }
  exec sudo -E env APP_DIR="$APP_DIR" DATA_DIR="$DATA_DIR" PANEL_PORT="$PANEL_PORT" \
    IDONTPANEL_INPUT_SOURCE="$SOURCE_DIR" IDONTPANEL_INPUT_WRAPPER="$WRAPPER_PATH" \
    bash "$WRAPPER_PATH" "${ARGS[@]}"
fi
if [[ -n "${IDONTPANEL_INPUT_SOURCE:-}" ]]; then SOURCE_DIR="$IDONTPANEL_INPUT_SOURCE"; fi
if [[ -n "${IDONTPANEL_INPUT_WRAPPER:-}" ]]; then WRAPPER_PATH="$IDONTPANEL_INPUT_WRAPPER"; fi

# Existing deployments use the dedicated fast updater. It stages and builds the
# immutable Panel image while the old container serves traffic, then replaces
# only the Panel service. It deliberately skips the fresh-install bootstrap,
# full DATA_DIR archive, database provisioning and Node service operations.
if [[ "$SUBCOMMAND" == "update" ]]; then
  [[ -s "$SOURCE_DIR/update.sh" ]] || { echo "Fast updater is missing from source: $SOURCE_DIR/update.sh" >&2; exit 1; }
  exec bash "$SOURCE_DIR/update.sh" --app-dir "$APP_DIR"
fi

# The ZIP bootstrap needs curl/Python before the official installer can run.
if ! command -v curl >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1 || ! command -v openssl >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    apt_optional_refresh
    apt_optional_install curl ca-certificates python3 openssl || { echo "[IDONT PANEL] Required bootstrap packages could not be installed." >&2; exit 1; }
  elif command -v dnf >/dev/null 2>&1; then
    dnf install -y curl ca-certificates python3 openssl
  elif command -v yum >/dev/null 2>&1; then
    yum install -y curl ca-certificates python3 openssl
  else
    echo "curl and python3 are required to bootstrap the pinned official installer." >&2
    exit 1
  fi
fi

# Never create a partial APP_DIR when the operator asked for an update on a
# server that does not yet have a Compose deployment.
if [[ "$SUBCOMMAND" == "update" ]] && { [[ ! -f "$APP_DIR/docker-compose.yml" ]] || ! grep -Eq '(idontpanel|idont)/panel' "$APP_DIR/docker-compose.yml"; }; then
  echo "No existing IDONT PANEL Compose deployment was found at $APP_DIR. Use the install command for a new deployment." >&2
  exit 1
fi

export APP_NAME APP_DIR DATA_DIR

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/idontpanel-installer.XXXXXX")"
chmod 0700 "$TMP_DIR"
cleanup() { rm -rf -- "$TMP_DIR"; }
trap cleanup EXIT INT TERM
mkdir -p "$TMP_DIR/lib"

fetch_file() {
  local remote="$1" destination="$2"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 120 "$remote" -o "$destination" || {
    echo "Failed to download the pinned official installer component: $remote" >&2
    exit 1
  }
  [[ -s "$destination" ]] || { echo "Downloaded empty installer component: $remote" >&2; exit 1; }
}

readonly PATCH_REVISION="pro-adapter-15"
readonly CACHE_STAMP="${PG_SCRIPTS_COMMIT}:${PATCH_REVISION}"
if [[ -s "$CACHE_DIR/PASARGUARD_SCRIPTS_STAMP" ]] && \
   [[ "$(cat "$CACHE_DIR/PASARGUARD_SCRIPTS_STAMP")" == "$CACHE_STAMP" ]] && \
   [[ -s "$CACHE_DIR/pasarguard.sh" ]]; then
  cp "$CACHE_DIR/pasarguard.sh" "$TMP_DIR/pasarguard.sh"
  cp -a "$CACHE_DIR/lib/." "$TMP_DIR/lib/"
else
  fetch_file "$PG_SCRIPTS_RAW/pasarguard.sh" "$TMP_DIR/pasarguard.sh"
  for lib in common.sh system.sh docker.sh github.sh env.sh pasarguard-backup.sh pasarguard-restore.sh; do
    fetch_file "$PG_SCRIPTS_RAW/lib/$lib" "$TMP_DIR/lib/$lib"
  done

  python3 - "$TMP_DIR/pasarguard.sh" <<'PY'
from pathlib import Path
import re, sys
p = Path(sys.argv[1])
s = p.read_text()

# Rebrand upstream user-facing installation banner while retaining internal compatibility identifiers.
s = s.replace("PASARGUARD PRO", "IDONT PANEL")
s = s.replace("PasarGuard Pro", "IDONT PANEL")

def once(old: str, new: str, label: str):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"Upstream installer patch mismatch for {label}: expected 1 anchor, found {n}. No installation was started.")
    s = s.replace(old, new, 1)

once('''SCRIPT_COMMIT_SHA="${SCRIPT_COMMIT_SHA:-__SCRIPT_COMMIT_SHA__}"''', '''SCRIPT_COMMIT_SHA="${SCRIPT_COMMIT_SHA:-95845c7638dd02f59cbc88443424cf56f428c071}"''', "official installer commit identity")

def function(name: str, next_name: str, body: str):
    global s
    pattern = rf"(?ms)^{re.escape(name)}\(\) \{{.*?^(?={re.escape(next_name)}\(\) \{{)"
    s2, n = re.subn(pattern, body.rstrip() + "\n", s, count=1)
    if n != 1:
        raise SystemExit(f"Could not safely adapt upstream function {name}; no installation was started.")
    s = s2

function("install_pasarguard_script", "is_pasarguard_installed", r'''install_pasarguard_script() {
    install -m 0755 "$IDONTPANEL_WRAPPER_PATH" /usr/local/bin/idontpanel
    colorized_echo green "IDONT PANEL command installed at /usr/local/bin/idontpanel"
}
''')
function("update_pasarguard_script", "update_pasarguard", r'''update_pasarguard_script() {
    install -m 0755 "$IDONTPANEL_WRAPPER_PATH" /usr/local/bin/idontpanel
    colorized_echo green "IDONT PANEL command wrapper refreshed"
}
''')
function("uninstall_pasarguard_script", "uninstall_pasarguard", r'''uninstall_pasarguard_script() {
    if [ -f "/usr/local/bin/idontpanel" ]; then
        colorized_echo yellow "Removing IDONT PANEL command"
        rm -f "/usr/local/bin/idontpanel"
    fi
    rm -rf "/usr/local/lib/idontpanel-scripts"
}
''')
function("uninstall_pasarguard_docker_images", "uninstall_pasarguard_data_files", r'''uninstall_pasarguard_docker_images() {
    local images
    images=$(docker images --format '{{.Repository}} {{.ID}}' | awk '$1 ~ /^idontpanel\/panel(:|$)/ {print $2}' | sort -u)
    if [ -z "$images" ]; then
        colorized_echo yellow "IDONT PANEL Docker image not found"
        return 0
    fi
    for image in $images; do
        if docker ps -a --filter "ancestor=$image" -q | grep -q .; then
            colorized_echo yellow "Skipping image $image because a container still uses it"
            continue
        fi
        docker rmi "$image" >/dev/null 2>&1 || colorized_echo yellow "Could not remove image $image"
    done
}
''')

once('''update_pasarguard() {
    $COMPOSE -f $COMPOSE_FILE -p "$APP_NAME" pull
}''', '''update_pasarguard() {
    yq -i '.services.pasarguard.image = strenv(IDONTPANEL_IMAGE)' "$COMPOSE_FILE"
}''', "local source update")

once('''    mkdir -p "$DATA_DIR"
    mkdir -p "$APP_DIR"''', '''    mkdir -p "$DATA_DIR"
    mkdir -p "$APP_DIR"
    mkdir -p "$APP_DIR/source"
    cp -a "$IDONTPANEL_SOURCE_STAGING/." "$APP_DIR/source/"''', "Pro source staging")
once('''    curl -fsL "$FILES_URL_PREFIX/main/.env.example" -o "$APP_DIR/.env"''', '''    if [ ! -s "$APP_DIR/.env" ]; then
        cp "$IDONTPANEL_SOURCE_DIR/.env.example" "$APP_DIR/.env"
    fi
    local pro_key
    pro_key=$(sed -nE 's/^[[:space:]]*PASARGUARD_ENCRYPTION_KEY[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\\1/p' "$APP_DIR/.env" | tail -n1)
    if [[ -z "$pro_key" ]]; then
        pro_key=$(openssl rand -base64 32 | tr '+/' '-_')
        [[ "$pro_key" =~ ^[A-Za-z0-9_-]{43}=$ ]] || { colorized_echo red "Could not generate a valid Pro encryption key"; return 1; }
        sed -i -E '/^[[:space:]]*PASARGUARD_ENCRYPTION_KEY[[:space:]]*=/d' "$APP_DIR/.env"
        printf '\n# Persistent key used to encrypt IDONT PANEL Node credentials and WARP profiles\nPASARGUARD_ENCRYPTION_KEY = "%s"\n' "$pro_key" >> "$APP_DIR/.env"
    fi
    if [ -n "${IDONTPANEL_PANEL_PORT:-}" ]; then
        set_or_uncomment_env_var "UVICORN_PORT" "$IDONTPANEL_PANEL_PORT" false "$APP_DIR/.env"
    fi
    if [ -n "${IDONTPANEL_SUBSCRIPTION_PORT:-}" ]; then
        set_or_uncomment_env_var "IDONTPANEL_SUBSCRIPTION_PORT" "$IDONTPANEL_SUBSCRIPTION_PORT" false "$APP_DIR/.env"
    fi''', "Pro environment and encryption key")

once('''    COMPOSE_FILES_URL_PREFIX="https://raw.githubusercontent.com/pasarguard/scripts/main/docker-compose"''', '''    COMPOSE_FILES_URL_PREFIX="https://raw.githubusercontent.com/PasarGuard/scripts/95845c7638dd02f59cbc88443424cf56f428c071/docker-compose"''', "pinned compose templates")
once('''        curl -fsL "$FILES_URL_PREFIX/main/docker-compose.yml" -o "$COMPOSE_FILE"''', '''        curl -fsL "$COMPOSE_FILES_URL_PREFIX/pasarguard-sqlite.yml" -o "$COMPOSE_FILE"''', "official SQLite compose template")
once('''        SQLALCHEMY_DATABASE_URL=$(sqlite_absolute_database_url "$db_driver_scheme" "$DATA_DIR/db.sqlite3")''', '''        SQLALCHEMY_DATABASE_URL=$(sqlite_absolute_database_url "$db_driver_scheme" "/var/lib/pasarguard/db.sqlite3")''', "SQLite container DB path")

once('''    local target_image="pasarguard/panel:${pasarguard_version}"
    if [ "$pasarguard_version" == "latest" ]; then
        target_image="pasarguard/panel:latest"
    fi
    set_pasarguard_panel_image "$target_image"''', '''    local target_image="${IDONTPANEL_IMAGE}"
    set_pasarguard_panel_image "$target_image"
    sed -i \
        -e "s|/var/lib/pasarguard:/var/lib/pasarguard|${DATA_DIR}:/var/lib/pasarguard|g" \
        -e "s|/var/lib/mysql/pasarguard:/var/lib/mysql|${DATA_DIR}/mysql:/var/lib/mysql|g" \
        -e "s|/var/lib/postgresql/pasarguard:/var/lib/postgresql/data|${DATA_DIR}/postgresql:/var/lib/postgresql/data|g" \
        -e "s|container_name: pgadmin|container_name: idontpanel-pgadmin|g" "$COMPOSE_FILE"
    yq -i '.services.pasarguard.build.context = strenv(APP_DIR) + "/source" | .services.pasarguard.build.dockerfile = "Dockerfile" | .services.pasarguard.pull_policy = "build"' "$COMPOSE_FILE"
    yq -i '.services.pasarguard.healthcheck = {"test":["CMD", "/code/healthcheck.sh"], "interval":"15s", "timeout":"5s", "retries":12, "start_period":"60s"}' "$COMPOSE_FILE"''', "Pro image and Compose adaptation")

once('''        found_paths=("/var/lib/mysql/pasarguard")''', '''        found_paths=("$DATA_DIR/mysql")''', "MySQL data isolation")
once('''        found_paths=("/var/lib/postgresql/pasarguard")''', '''        found_paths=("$DATA_DIR/postgresql")''', "PostgreSQL data isolation")

function("enable_pasarguard_ssl_env", "disable_pasarguard_ssl_env", r'''enable_pasarguard_ssl_env() {
    local cert_file="$1"
    local key_file="$2"
    local ca_type="${3:-public}"
    local container_cert="$cert_file"
    local container_key="$key_file"
    if [[ "$container_cert" == "$DATA_DIR/"* ]]; then container_cert="/var/lib/pasarguard/${container_cert#"$DATA_DIR"/}"; fi
    if [[ "$container_key" == "$DATA_DIR/"* ]]; then container_key="/var/lib/pasarguard/${container_key#"$DATA_DIR"/}"; fi
    set_or_uncomment_env_var "UVICORN_SSL_CERTFILE" "$container_cert" true "$ENV_FILE"
    set_or_uncomment_env_var "UVICORN_SSL_KEYFILE" "$container_key" true "$ENV_FILE"
    set_or_uncomment_env_var "UVICORN_SSL_CA_TYPE" "$ca_type" true "$ENV_FILE"
}
''')

once('''if ! "$acme_bin" --issue -d "$domain" --standalone --httpport "$http_port" --force; then''', '''if ! run_acme_issue_or_reuse "$acme_bin" --issue -d "$domain" --standalone --httpport "$http_port"; then''', "ACME domain renewal guard")
once('''    if ! "$acme_bin" --issue \\
        "${domain_args[@]}" \\
        --standalone \\
        --server letsencrypt \\
        --certificate-profile shortlived \\
        --days 6 \\
        --httpport "$http_port" \\
        --force; then''', '''    if ! run_acme_issue_or_reuse "$acme_bin" --issue \\
        "${domain_args[@]}" \\
        --standalone \\
        --server letsencrypt \\
        --certificate-profile shortlived \\
        --days 6 \\
        --httpport "$http_port"; then''', "ACME IP renewal guard")
s = s.replace('''        rm -rf "${HOME}/.acme.sh/${domain}" "$cert_dir" 2>/dev/null || true
        return 1''', '''        colorized_echo yellow "Keeping any previously installed certificate files for recovery."
        return 1''')
s = s.replace('''        rm -rf "${HOME}/.acme.sh/${ipv4}" "$cert_dir" 2>/dev/null || true
        [ -n "$ipv6" ] && rm -rf "${HOME}/.acme.sh/${ipv6}" 2>/dev/null || true
        return 1''', '''        colorized_echo yellow "Keeping any previously installed IP certificate files for recovery."
        return 1''')

s = s.replace('CLI_PROG_NAME="pasarguard cli"', 'CLI_PROG_NAME="idontpanel cli"')
s = s.replace('grep -qE "^${prefixed_vol}$|^${vol_name}$"', 'grep -Fxq "$prefixed_vol"')
s = s.replace('grep -E "^${prefixed_vol}$|^${vol_name}$" | head -n1', 'grep -Fx "$prefixed_vol" | head -n1')
s = s.replace('TUI_PROG_NAME="pasarguard tui"', 'TUI_PROG_NAME="idontpanel tui"')
s = s.replace('print_script_execution_header "pasarguard"', 'print_script_execution_header "IDONT PANEL"')
s = s.replace('Usage: pasarguard ', 'Usage: idontpanel ')
s = s.replace("pasarguard\'s not installed!", "IDONT PANEL is not installed!")
s = s.replace("pasarguard\'s already up", "IDONT PANEL is already up")
s = s.replace("Pulling latest version", "Building the IDONT PANEL source image")
s = s.replace("Restarting pasarguard\'s services", "Restarting IDONT PANEL services")
s = s.replace('Installing $pasarguard_version version', 'Installing IDONT PANEL ${IDONT_PANEL_VERSION}')
s = s.replace('Do you really want to uninstall pasarguard?', 'Do you really want to uninstall IDONT PANEL?')
s = s.replace("pasarguard's data files too", "IDONT PANEL's data files too")
s = s.replace('pasarguard Help', 'IDONT PANEL Help')
s = s.replace('pasarguard installed successfully', 'IDONT PANEL installed successfully')
s = s.replace('pasarguard updated successfully', 'IDONT PANEL updated successfully')
s = s.replace('pasarguard successfully restarted', 'IDONT PANEL successfully restarted')

anchor = '# Handle @ symbol if used in installation (skip it)'
if s.count(anchor) != 1:
    raise SystemExit("Could not locate official installer bootstrap insertion point")
s = s.replace(anchor, 'source "$IDONTPANEL_SOURCE_DIR/scripts/acme-issue-guard.sh"\n\n' + anchor, 1)
p.write_text(s)
PY
fi

install -d -m 0755 "$CACHE_DIR/lib"
install -m 0644 "$TMP_DIR/pasarguard.sh" "$CACHE_DIR/pasarguard.sh"
for lib in common.sh system.sh docker.sh github.sh env.sh pasarguard-backup.sh pasarguard-restore.sh; do
  install -m 0644 "$TMP_DIR/lib/$lib" "$CACHE_DIR/lib/$lib"
done
printf '%s\n' "$CACHE_STAMP" > "$CACHE_DIR/PASARGUARD_SCRIPTS_STAMP"
chmod 0644 "$CACHE_DIR/PASARGUARD_SCRIPTS_STAMP"

# Only switch to a newer ZIP source after the pinned official engine and all
# adapter patches have been downloaded and validated successfully.
# When a newer ZIP is used with the explicit update command, stage its source
# beside the live tree and switch it atomically; keep the prior source for rollback.
if [[ "$SUBCOMMAND" == "update" && "$WRAPPER_PATH" != /usr/local/bin/idontpanel ]]; then
  # Accept legacy Compose installations without APP_DIR/source. The existing
  # immutable image remains available for rollback while the ZIP source is staged.
  install -d -m 0750 "$APP_DIR"
  SOURCE_STAGE="$APP_DIR/.source-update.$$"
  SOURCE_BACKUP=""
  if [[ -d "$APP_DIR/source" ]]; then SOURCE_BACKUP="$APP_DIR/source.backup.$(date -u +%Y%m%dT%H%M%SZ).$$"; fi
  rm -rf -- "$SOURCE_STAGE"
  mkdir -p "$SOURCE_STAGE"
  cp -a "$SOURCE_DIR/." "$SOURCE_STAGE/"
  if [[ -n "$SOURCE_BACKUP" ]]; then mv "$APP_DIR/source" "$SOURCE_BACKUP"; fi
  if ! mv "$SOURCE_STAGE" "$APP_DIR/source"; then
    [[ -z "$SOURCE_BACKUP" || ! -d "$SOURCE_BACKUP" ]] || mv "$SOURCE_BACKUP" "$APP_DIR/source"
    echo "Could not switch to the new source tree; previous source has been retained." >&2
    exit 1
  fi
  SOURCE_DIR="$APP_DIR/source"
fi
export IDONTPANEL_SOURCE_DIR="$SOURCE_DIR"
export IDONTPANEL_SOURCE_STAGING="$SOURCE_DIR"
export IDONTPANEL_WRAPPER_PATH="$WRAPPER_PATH"
export IDONT_PANEL_VERSION="$(cat "$SOURCE_DIR/IDONT_PANEL_VERSION" 2>/dev/null || echo 0.9.0)"
export IDONTPANEL_IMAGE="idont/panel:${IDONT_PANEL_VERSION}"
export IDONTPANEL_PANEL_PORT="$PANEL_PORT"
export IDONTPANEL_SUBSCRIPTION_PORT="$SUBSCRIPTION_PORT"

open_secondary_port() {
  if [[ -n "$SUBSCRIPTION_PORT" ]] && command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -qi '^Status: active'; then
    ufw allow "${SUBSCRIPTION_PORT}/tcp" comment 'IDONT PANEL secondary Panel listener' >/dev/null || {
      echo "Warning: UFW could not open secondary port ${SUBSCRIPTION_PORT}/tcp; configure your firewall manually." >&2
    }
  fi
}

# A ZIP-driven update is intentionally handled here instead of relying on the
# upstream image-pull updater. It snapshots every local persistent input before
# building, applies only the Panel service, waits for health, and restores the
# previous source/config/data if the new container does not become healthy.
restore_staged_source() {
  if [[ -n "${SOURCE_BACKUP:-}" && -d "$SOURCE_BACKUP" ]]; then
    rm -rf -- "$APP_DIR/source"
    mv "$SOURCE_BACKUP" "$APP_DIR/source"
  fi
}
if [[ "$SUBCOMMAND" == "update" && "$WRAPPER_PATH" != /usr/local/bin/idontpanel ]]; then
  COMPOSE_FILE="$APP_DIR/docker-compose.yml"
  # The release source is staged at APP_DIR/source. Older Compose files used
  # APP_DIR itself as build context, which meant the new staged code was never
  # compiled and Docker could recreate the previous version.
  python3 - "$COMPOSE_FILE" "$APP_DIR" <<'PYCOMPOSE'
from pathlib import Path
import re, sys
compose = Path(sys.argv[1])
app_dir = Path(sys.argv[2]).resolve()
source_dir = (app_dir / "source").resolve()
text = compose.read_text()
pattern = re.compile(r'(?m)^(\s*context:\s*)([^#\r\n]+?)(\s*(?:#.*)?)$')
matches = list(pattern.finditer(text))
if not matches:
    raise SystemExit("Cannot identify the Panel Docker build context safely.")
# Only accept the known legacy root context or the canonical staged source
# directory. Reject arbitrary paths and anything resolving outside APP_DIR.
match = next((m for m in matches if m.group(2).strip() in (".", "./source", "source")
              or Path(m.group(2).strip()).is_absolute()), None)
if match is None:
    raise SystemExit("Cannot identify the Panel Docker build context safely.")
raw = match.group(2).strip().strip('"\'')
if raw.startswith("${APP_DIR}/"):
    raw = str(app_dir / raw[len("${APP_DIR}/"):])
elif raw.startswith("$APP_DIR/"):
    raw = str(app_dir / raw[len("$APP_DIR/"):])
resolved = (app_dir / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
if resolved not in (app_dir, source_dir):
    raise SystemExit("Refusing an unexpected Docker build context outside the Panel source directory.")
replacement = match.group(1) + "./source" + match.group(3)
text = text[:match.start()] + replacement + text[match.end():]
compose.write_text(text)
PYCOMPOSE
  [[ -s "$COMPOSE_FILE" && -s "$APP_DIR/.env" ]] || {
    echo "Existing Compose file or .env is missing; refusing an unsafe update." >&2
    restore_staged_source
    exit 1
  }
  command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1 || {
    echo "Docker Compose v2 is required for a safe ZIP update." >&2; restore_staged_source; exit 1;
  }
  docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" config -q || {
    echo "The current Compose configuration is invalid; no changes were applied." >&2; restore_staged_source; exit 1;
  }
  [[ -d "$DATA_DIR" ]] || { echo "Persistent data directory $DATA_DIR is missing; refusing to continue." >&2; restore_staged_source; exit 1; }

  # Refuse to migrate a database unless its files are proven to live under the
  # persistent data directory that will be archived. This prevents a false
  # promise of rollback for remote DBs or Docker named volumes.
  COMPOSE_CONFIG_JSON="$(docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" config --format json)" || {
    echo "Could not inspect the resolved Compose mounts; refusing an unsafe database update." >&2
    restore_staged_source
    exit 1
  }
  if ! python3 - "$APP_DIR/.env" "$COMPOSE_CONFIG_JSON" "$DATA_DIR" <<'PYDB'
import json, re, sys
from pathlib import Path
from urllib.parse import urlsplit
env_path, compose_text, data_dir = sys.argv[1:]
env = {}
for raw in Path(env_path).read_text().splitlines():
    line = raw.strip()
    if not line or line.startswith('#') or '=' not in line: continue
    key, value = line.split('=', 1)
    env[key.strip()] = value.strip().strip('"').strip("'")
url = env.get('SQLALCHEMY_DATABASE_URL')
if not url: raise SystemExit('SQLALCHEMY_DATABASE_URL is missing; database storage cannot be verified.')
parsed = urlsplit(url)
config = json.loads(compose_text)
services = config.get('services', {})
data = Path(data_dir).resolve()
def covered(service, target=None):
    for mount in service.get('volumes', []):
        if mount.get('type') != 'bind': continue
        source = Path(mount.get('source', '/')).resolve()
        dest = mount.get('target')
        try: source.relative_to(data)
        except ValueError: continue
        if target is None or dest == target or (target and target.startswith(dest.rstrip('/') + '/')): return True
    return False
if parsed.scheme.startswith('sqlite'):
    db_path = '/' + parsed.path.lstrip('/')
    panel_service = services.get('pasarguard', {})
    if not db_path.startswith('/var/lib/pasarguard/') or not covered(panel_service, '/var/lib/pasarguard'):
        raise SystemExit('SQLite database is not mounted from the local persistent data directory.')
else:
    host = parsed.hostname
    service = services.get(host or '')
    db_mount = False
    if service:
        for mount in service.get('volumes', []):
            if mount.get('type') != 'bind': continue
            target = mount.get('target', '')
            if not (target.startswith('/var/lib/mysql') or target.startswith('/var/lib/postgresql/')): continue
            source = Path(mount.get('source', '/')).resolve()
            try: source.relative_to(data)
            except ValueError: continue
            db_mount = True
            break
    if not db_mount:
        raise SystemExit('Database appears external or uses a volume outside DATA_DIR; create and verify an external DB backup before updating.')
PYDB
  then
    echo "Database backup preflight failed; update cancelled before any container or database changes." >&2
    restore_staged_source
    exit 1
  fi
  BACKUP_ROOT="$APP_DIR/backups"
  BACKUP_DIR="$BACKUP_ROOT/zip-update-$(date -u +%Y%m%dT%H%M%SZ)-$$"
  mkdir -p "$BACKUP_DIR"
  chmod 0700 "$BACKUP_DIR"
  cp -a "$APP_DIR/.env" "$BACKUP_DIR/.env"
  cp -a "$COMPOSE_FILE" "$BACKUP_DIR/docker-compose.yml"
  if [[ -f "$APP_DIR/IDONT_PANEL_VERSION" ]]; then
    cp -a "$APP_DIR/IDONT_PANEL_VERSION" "$BACKUP_DIR/IDONT_PANEL_VERSION"
  else
    : > "$BACKUP_DIR/no-previous-version-file"
  fi
  [[ ! -d "$SOURCE_BACKUP" ]] || printf '%s\n' "$SOURCE_BACKUP" > "$BACKUP_DIR/previous-source-path"
  if ! tar -cpf "$BACKUP_DIR/persistent-data.tar" -C "$(dirname "$DATA_DIR")" "$(basename "$DATA_DIR")"; then
    echo "Could not snapshot persistent data; update cancelled." >&2
    restore_staged_source
    exit 1
  fi
  printf '%s\n' "$IDONT_PANEL_VERSION" > "$BACKUP_DIR/target-version"
  # Pin the Compose image tag to this exact ZIP release so both build and
  # subsequent service management resolve the same locally built image.
  python3 - "$APP_DIR/.env" "$IDONTPANEL_IMAGE" "$SUBSCRIPTION_PORT" <<'PYENV'
from pathlib import Path
import re, sys
p = Path(sys.argv[1])
image = sys.argv[2]
port = sys.argv[3]
s = p.read_text() if p.exists() else ""
def set_value(name, value):
    global s
    line = f"{name}={value}"
    pattern = re.compile(rf"(?m)^\s*#?\s*{re.escape(name)}\s*=.*$")
    if pattern.search(s):
        s = pattern.sub(line, s, count=1)
    else:
        s = s.rstrip() + "\n" + line + "\n"
set_value("IDONTPANEL_IMAGE", image)
if port:
    set_value("IDONTPANEL_SUBSCRIPTION_PORT", port)
p.write_text(s)
PYENV
  python3 - "$COMPOSE_FILE" "$IDONTPANEL_IMAGE" <<'PYIMAGE'
from pathlib import Path
import re, sys
p = Path(sys.argv[1])
image = sys.argv[2]
s = p.read_text()
pattern = re.compile(r'(?m)^(\s*image:\s*).*(idontpanel|idont)/panel[^\r\n]*$')
s2, count = pattern.subn(lambda m: m.group(1) + image, s, count=1)
if count != 1:
    raise SystemExit("Could not safely update the Panel image tag in docker-compose.yml.")
p.write_text(s2)
PYIMAGE
  docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" config -q || {
    echo "Updated Compose configuration is invalid; restoring the previous environment." >&2
    cp -a "$BACKUP_DIR/.env" "$APP_DIR/.env"
    restore_staged_source
    exit 1
  }
  echo "Backup created at: $BACKUP_DIR"
  [[ -s "$SOURCE_DIR/IDONT_PANEL_VERSION" && "$(cat "$SOURCE_DIR/IDONT_PANEL_VERSION")" == "$IDONT_PANEL_VERSION" ]] || {
    echo "The staged Panel source version marker is missing or inconsistent." >&2
    cp -a "$BACKUP_DIR/.env" "$APP_DIR/.env"
    cp -a "$BACKUP_DIR/docker-compose.yml" "$COMPOSE_FILE"
    restore_staged_source
    exit 1
  }
  for required in Dockerfile Dockerfile.prebuilt pyproject.toml uv.lock dashboard/package.json dashboard/bun.lock app/version.py; do
    [[ -s "$SOURCE_DIR/$required" ]] || {
      echo "Required source file is missing or empty: $required" >&2
      cp -a "$BACKUP_DIR/.env" "$APP_DIR/.env"
      cp -a "$BACKUP_DIR/docker-compose.yml" "$COMPOSE_FILE"
      restore_staged_source
      exit 1
    }
  done
  SOURCE_FILE_COUNT="$(find "$SOURCE_DIR" -type f ! -path '*/.git/*' ! -path '*/node_modules/*' ! -path '*/.venv/*' | wc -l)"
  [[ "$SOURCE_FILE_COUNT" -gt 100 ]] || {
    echo "The staged source tree appears incomplete ($SOURCE_FILE_COUNT files); update cancelled." >&2
    cp -a "$BACKUP_DIR/.env" "$APP_DIR/.env"
    cp -a "$BACKUP_DIR/docker-compose.yml" "$COMPOSE_FILE"
    restore_staged_source
    exit 1
  }
  echo "Validated $SOURCE_FILE_COUNT Panel source files. Building the new release with BuildKit cache..."

  build_panel_image() {
    # Release bundles may carry a CI-built dashboard. Use the lightweight
    # backend-only Dockerfile only when that complete artifact is present.
    if [[ -s "$APP_DIR/source/dashboard/build/index.html" \
      && -s "$APP_DIR/source/dashboard/build/statics/locales/fa.json" \
      && -s "$APP_DIR/source/dashboard/build/statics/locales/en.json" \
      && -s "$APP_DIR/source/dashboard/build/statics/locales/zh.json" \
      && -s "$APP_DIR/source/dashboard/build/statics/locales/ru.json" \
      && -s "$APP_DIR/source/dashboard/build/statics/favicon/idont-panel-logo.png" ]] \
      && grep -q '"multiplier"' "$APP_DIR/source/dashboard/build/statics/locales/fa.json" \
      && grep -q '"styleVipTemplate"' "$APP_DIR/source/dashboard/build/statics/locales/en.json" \
      && grep -q '"developerCredit"' "$APP_DIR/source/dashboard/build/statics/locales/en.json"; then
      yq -i '.services.pasarguard.build.dockerfile = "Dockerfile.prebuilt"' "$COMPOSE_FILE"
    else
      yq -i '.services.pasarguard.build.dockerfile = "Dockerfile"' "$COMPOSE_FILE"
    fi
    DOCKER_BUILDKIT=1 COMPOSE_DOCKER_CLI_BUILD=1 BUILDKIT_PROGRESS=plain \
      docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" build --progress=plain pasarguard
  }
  recreate_panel_service() {
    docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" up -d --no-deps --force-recreate pasarguard
  }

  rollback_update() {
    local reason="$1"
    echo "Update failed: $reason" >&2
    echo "Restoring previous source, environment, Compose file and persistent data..." >&2
    if [[ -d "$SOURCE_BACKUP" ]]; then
      rm -rf -- "$APP_DIR/source.failed-update"
      [[ ! -d "$APP_DIR/source" ]] || mv "$APP_DIR/source" "$APP_DIR/source.failed-update"
      mv "$SOURCE_BACKUP" "$APP_DIR/source"
    fi
    cp -a "$BACKUP_DIR/.env" "$APP_DIR/.env"
    cp -a "$BACKUP_DIR/docker-compose.yml" "$COMPOSE_FILE"
    if [[ -f "$BACKUP_DIR/IDONT_PANEL_VERSION" ]]; then
      cp -a "$BACKUP_DIR/IDONT_PANEL_VERSION" "$APP_DIR/IDONT_PANEL_VERSION"
    elif [[ -f "$BACKUP_DIR/no-previous-version-file" ]]; then
      rm -f "$APP_DIR/IDONT_PANEL_VERSION"
    fi
    local restore_parent restore_stage
    restore_parent="$(dirname "$DATA_DIR")"
    restore_stage="${DATA_DIR}.restore-staging.$$"
    if [[ ! -s "$BACKUP_DIR/persistent-data.tar" ]] || ! tar -tf "$BACKUP_DIR/persistent-data.tar" >/dev/null 2>&1; then
      echo "CRITICAL: persistent-data backup is missing or invalid; live data was NOT removed." >&2
      echo "Backup retained at: $BACKUP_DIR" >&2
      exit 1
    fi
    rm -rf -- "$restore_stage"
    mkdir -p -- "$restore_stage" || { echo "Cannot create restore staging directory; live data was NOT removed." >&2; exit 1; }
    if ! tar -xpf "$BACKUP_DIR/persistent-data.tar" -C "$restore_stage"; then
      rm -rf -- "$restore_stage"
      echo "CRITICAL: backup extraction failed; live data was NOT removed." >&2
      exit 1
    fi
    # The archive contains the DATA_DIR basename. Verify it before swapping.
    local staged_data="$restore_stage/$(basename "$DATA_DIR")"
    if [[ ! -d "$staged_data" ]]; then
      rm -rf -- "$restore_stage"
      echo "CRITICAL: backup does not contain expected data directory; live data was NOT removed." >&2
      exit 1
    fi
    local old_data="${DATA_DIR}.failed-update.$$"
    [[ ! -e "$old_data" ]] || { rm -rf -- "$restore_stage"; echo "Refusing to overwrite previous data recovery directory: $old_data" >&2; exit 1; }
    if [[ -e "$DATA_DIR" ]]; then mv -- "$DATA_DIR" "$old_data" || { rm -rf -- "$restore_stage"; exit 1; }; fi
    if ! mv -- "$staged_data" "$DATA_DIR"; then
      [[ ! -e "$old_data" ]] || mv -- "$old_data" "$DATA_DIR"
      rm -rf -- "$restore_stage"
      echo "CRITICAL: restore swap failed; attempted to preserve original data." >&2
      exit 1
    fi
    rm -rf -- "$restore_stage"
    # Keep old data until the restored service is running; do not delete it here.
    echo "Previous data retained at: $old_data" >&2
    build_panel_image || true
    recreate_panel_service || true
    echo "Rollback attempted. Backup retained at: $BACKUP_DIR" >&2
    exit 1
  }

  if ! build_panel_image; then
    rollback_update "Panel image build failed"
  fi
  if ! recreate_panel_service; then
    rollback_update "Panel container could not be recreated"
  fi

  healthy=0
  for _ in $(seq 1 100); do
    cid="$(docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" ps -q pasarguard 2>/dev/null || true)"
    if [[ -n "$cid" ]]; then
      health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || true)"
      has_healthcheck="$(docker inspect --format '{{if .Config.Healthcheck}}yes{{else}}no{{end}}' "$cid" 2>/dev/null || echo no)"
      if [[ "$has_healthcheck" == yes && "$health" == healthy ]]; then healthy=1; break; fi
      if [[ "$has_healthcheck" == no && "$health" == running ]]; then healthy=1; break; fi
      if [[ "$health" == exited || "$health" == dead || "$health" == unhealthy ]]; then break; fi
    fi
    sleep 3
  done
  [[ "$healthy" == 1 ]] || rollback_update "Panel did not pass its container health check within 300 seconds"

  # A healthy Docker container alone is not enough: verify the exact backend
  # version and compiled dashboard that are now serving requests.
  cid="$(docker compose --project-name "$APP_NAME" --file "$COMPOSE_FILE" ps -q pasarguard)"
  runtime_version="$(docker exec "$cid" python -c 'from app.version import __version__; print(__version__)' 2>/dev/null || true)"
  [[ "$runtime_version" == "$IDONT_PANEL_VERSION" ]] || rollback_update "Running Panel version mismatch (expected $IDONT_PANEL_VERSION, got ${runtime_version:-unavailable})"
  docker exec "$cid" sh -lc 'test -s /code/dashboard/build/index.html && test -s /code/dashboard/build/statics/locales/fa.json && test -s /code/dashboard/build/statics/favicon/idont-panel-logo.png' \
    || rollback_update "Running dashboard bundle is incomplete or missing the Host multiplier UI"

  # Persist the installed source version only after backend and dashboard match.
  if ! install -m 0644 "$SOURCE_DIR/IDONT_PANEL_VERSION" "$APP_DIR/IDONT_PANEL_VERSION"; then
    rollback_update "Could not persist the installed Panel version metadata"
  fi
  # Refresh the installed wrapper only after the new Panel is healthy.
  [[ ! -f "${SOURCE_DIR:-}/scripts/idont-tune.sh" ]] || bash "$SOURCE_DIR/scripts/idont-tune.sh" "$APP_DIR" "${APP_NAME:-}" || true
  open_secondary_port
  install -m 0755 "$WRAPPER_PATH" /usr/local/bin/idontpanel
  echo "IDONT PANEL Panel updated successfully to $IDONT_PANEL_VERSION."
  echo "Persistent data and Node services were not recreated. Backup retained at: $BACKUP_DIR"
  exit 0
fi

bash "$TMP_DIR/pasarguard.sh" "${ARGS[@]}"
[[ ! -f "${SOURCE_DIR:-}/scripts/idont-tune.sh" ]] || bash "$SOURCE_DIR/scripts/idont-tune.sh" "$APP_DIR" "${APP_NAME:-}" || true
open_secondary_port
run_neoexit_auto_install install
