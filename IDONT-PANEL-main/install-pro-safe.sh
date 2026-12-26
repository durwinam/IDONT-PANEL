#!/usr/bin/env bash
set -Eeuo pipefail

# IDONT PANEL Panel installer.
# Installation flow intentionally follows the official PasarGuard deployment model:
# Docker Compose, per-engine Compose topology, .env, SSL setup, health checks and CLI.
# Uses an exact-tag prebuilt fork image when available; otherwise builds the bundled fork source tree.

APP_VERSION="$(tr -d '\r\n' < "$(dirname -- "${BASH_SOURCE[0]:-.}")/IDONT_PANEL_VERSION" 2>/dev/null || echo 0.9.0)"
ORIGINAL_ARGS=("$@")
APP_NAME="idontpanel"
APP_DIR="${APP_DIR:-/opt/idontpanel}"
DATA_DIR="${DATA_DIR:-/var/lib/idontpanel}"
# Adopt the previous default location when upgrading an existing installation.
if [[ "$APP_DIR" == /opt/idontpanel && ! -e "$APP_DIR" && -d /opt/pasarguardpro ]]; then APP_DIR=/opt/pasarguardpro; fi
if [[ "$DATA_DIR" == /var/lib/idontpanel && ! -e "$DATA_DIR" && -d /var/lib/pasarguardpro ]]; then DATA_DIR=/var/lib/pasarguardpro; fi
SOURCE_DIR=""
DATABASE_KIND="${PASARGUARD_DATABASE:-}"
PANEL_PORT="${PANEL_PORT:-8000}"
SUBSCRIPTION_PORT="${IDONTPANEL_SUBSCRIPTION_PORT:-}"
PANEL_PORT_SET=false
SSL_MODE=""
EXISTING_INSTALL=false
EXISTING_TLS=false
SSL_DOMAIN=""
SSL_IP=""
SSL_IPV6=""
SSL_HTTP_PORT="80"
CUSTOM_CERT=""
CUSTOM_KEY=""
CUSTOM_CA_TYPE="public"
SSL_CERT_CONTAINER_PATH=""
SSL_KEY_CONTAINER_PATH=""
DB_NAME="idontpanel"
DB_USER="idontpanel"
DB_PASSWORD=""
MYSQL_ROOT_PASSWORD=""
PGADMIN_PASSWORD=""
MYSQL_BUFFER_POOL_SIZE="256M"
COMPOSE="docker compose"
ASSUME_YES=false
CLEAN_INSTALL=false
LEGACY_INSTALL=false
INTERRUPTED_BOOTSTRAP=false
LEGACY_DB_PATH=""
LEGACY_TEMPLATES_CONTAINER_PATH=""
LEGACY_LOG_LEVEL=""
LEGACY_ARCHIVE=""
LEGACY_QUARANTINE=""
BACKUP_ROOT="${IDONTPANEL_BACKUP_ROOT:-/var/backups/idontpanel}"
BIN_DIR="${IDONTPANEL_BIN_DIR:-/usr/local/bin}"

log(){ printf '\033[1;34m[IDONT PANEL Panel]\033[0m %s\n' "$*"; }
warn(){ printf '\033[1;33m[WARNING]\033[0m %s\n' "$*" >&2; }
fail(){ printf '\033[1;31m[ERROR]\033[0m %s\n' "$*" >&2; exit 1; }

show_brand_header(){
  [[ -t 1 ]] || return 0
  local cyan='\033[1;96m' reset='\033[0m' dim='\033[2m'
  printf "\n%b" "$cyan"
  printf '╔══════════════════════════════════════════════════════════════╗\n'
  printf '║                       IDONT PANEL                             ║\n'
  printf '║                 PANEL INSTALLATION EXPERIENCE               ║\n'
  printf '╚══════════════════════════════════════════════════════════════╝\n'
  printf "%b" "$reset"
  printf '%bVersion: %s  •  Database: selected before deployment%b\n\n' "$dim" "$APP_VERSION" "$reset"
}
step(){ printf '\n\033[1;96m◆ %s\033[0m\n' "$*"; }


usage(){
  cat <<'HELP'
IDONT PANEL Panel installer

Usage:
  sudo bash install.sh [--source-dir PATH] [--database sqlite|mysql|mariadb|postgresql|timescaledb]
                     [--app-dir PATH] [--data-dir PATH] [--port PORT]
                     [--ssl | --no-ssl | --ssl-domain DOMAIN | --ssl-ip ADDRESS]
                     [--ssl-http-port PORT] [--clean-install]

The database is selected before any installation starts. The selected engine,
its official-style Compose service topology, and SQLAlchemy URL are configured
as one consistent installation. Existing installations are never switched
between database engines automatically.
HELP
}

while (($#)); do
  case "$1" in
    --source-dir) [[ $# -ge 2 ]] || fail "--source-dir needs a path"; SOURCE_DIR="$2"; shift 2 ;;
    --database) [[ $# -ge 2 ]] || fail "--database needs a value"; DATABASE_KIND="${2,,}"; shift 2 ;;
    --clean-install) CLEAN_INSTALL=true; shift ;;
    --ssl) SSL_MODE=""; shift ;;
    --no-ssl) SSL_MODE=local; shift ;;
    --ssl-domain) [[ $# -ge 2 ]] || fail "--ssl-domain needs a domain"; SSL_MODE=domain; SSL_DOMAIN="$2"; shift 2 ;;
    --ssl-ip) [[ $# -ge 2 ]] || fail "--ssl-ip needs an IPv4 address"; SSL_MODE=ip; SSL_IP="$2"; shift 2 ;;
    --ssl-http-port) [[ $# -ge 2 ]] || fail "--ssl-http-port needs a port"; SSL_HTTP_PORT="$2"; shift 2 ;;
    --port) [[ $# -ge 2 ]] || fail "--port needs a value"; PANEL_PORT="$2"; PANEL_PORT_SET=true; shift 2 ;;
    --subscription-port) [[ $# -ge 2 ]] || fail "--subscription-port needs a value"; SUBSCRIPTION_PORT="$2"; shift 2 ;;
    --app-dir) [[ $# -ge 2 ]] || fail "--app-dir needs a path"; APP_DIR="$2"; shift 2 ;;
    --data-dir) [[ $# -ge 2 ]] || fail "--data-dir needs a path"; DATA_DIR="$2"; shift 2 ;;
    --yes|-y) ASSUME_YES=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) fail "Unknown argument: $1 (use --help)" ;;
  esac
done

show_brand_header
step "Preflight checks and installation plan"

if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || fail "Root privileges required. Run with sudo."
  exec sudo -E bash "$0" "${ORIGINAL_ARGS[@]}"
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/scripts/acme-issue-guard.sh"
SOURCE_DIR="$(realpath "${SOURCE_DIR:-$SCRIPT_DIR}")"
COMPOSE_FILE="${APP_DIR}/docker-compose.yml"
ENV_FILE="${APP_DIR}/.env"
PANEL_IMAGE_CONFIGURED=false
if [[ -z "${IDONTPANEL_IMAGE:-}" && -f "$ENV_FILE" ]]; then
  IDONTPANEL_IMAGE="$(sed -nE 's/^[[:space:]]*IDONTPANEL_IMAGE[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
fi
if [[ -n "${IDONTPANEL_IMAGE:-}" ]]; then PANEL_IMAGE_CONFIGURED=true; fi
PANEL_IMAGE="${IDONTPANEL_IMAGE:-idont/panel:${APP_VERSION}}"
if [[ "${IDONTPANEL_FORCE_LOCAL_BUILD:-0}" == "1" ]]; then
  # ZIP installs/reinstalls must build this exact bundled source. Do not pull a
  # stale image tag from the previous .env, even if that image is available.
  PANEL_IMAGE="idont/panel:${APP_VERSION}"
  IDONTPANEL_IMAGE="$PANEL_IMAGE"
  PANEL_IMAGE_CONFIGURED=true
  export IDONTPANEL_IMAGE
fi
[[ "$APP_DIR" = /* && "$DATA_DIR" = /* ]] || fail "APP_DIR and DATA_DIR must be absolute paths"
[[ "$APP_DIR" != *[[:space:]]* && "$DATA_DIR" != *[[:space:]]* && "$APP_DIR" != *:* && "$DATA_DIR" != *:* ]] || fail "APP_DIR and DATA_DIR must not contain spaces or colons"
[[ ! -L "$APP_DIR" && ! -L "$DATA_DIR" ]] || fail "APP_DIR and DATA_DIR must be real directories, not symlinks; refusing an ambiguous backup/move."
APP_DIR_REAL="$(realpath -m -- "$APP_DIR")"
DATA_DIR_REAL="$(realpath -m -- "$DATA_DIR")"
case "$DATA_DIR_REAL/" in "$APP_DIR_REAL/"*) fail "DATA_DIR must not be inside APP_DIR; Panel source quarantine would move the data." ;; esac
case "$APP_DIR_REAL/" in "$DATA_DIR_REAL/"*) fail "APP_DIR must not be inside DATA_DIR; source and persistent data must remain separate." ;; esac
BACKUP_ROOT="$(realpath -m -- "$BACKUP_ROOT")"
[[ "$BACKUP_ROOT" = /* && "$BACKUP_ROOT" != *[[:space:]]* ]] || fail "Backup directory must be an absolute path without spaces."
case "$BACKUP_ROOT/" in "$APP_DIR_REAL/"*|"$DATA_DIR_REAL/"*) fail "Backup directory must be outside APP_DIR and DATA_DIR to avoid recursive archives." ;; esac
[[ -f "$SOURCE_DIR/pyproject.toml" && -f "$SOURCE_DIR/Dockerfile" && -f "$SOURCE_DIR/pasarguard-cli.py" \
  && -s "$SOURCE_DIR/app/models/__init__.py" && -s "$SOURCE_DIR/app/models/stats.py" \
  && -s "$SOURCE_DIR/app/models/admin.py" \
  && -s "$SOURCE_DIR/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py" ]] \
  || fail "Invalid or incomplete Panel source tree (models package or required migration missing): $SOURCE_DIR"
[[ "$PANEL_PORT" =~ ^[0-9]+$ ]] && (( PANEL_PORT >= 1 && PANEL_PORT <= 65535 )) || fail "Invalid panel port: $PANEL_PORT"
if [[ -n "$SUBSCRIPTION_PORT" ]]; then
  [[ "$SUBSCRIPTION_PORT" =~ ^[0-9]+$ ]] && (( SUBSCRIPTION_PORT >= 1 && SUBSCRIPTION_PORT <= 65535 )) || fail "Invalid secondary subscription port: $SUBSCRIPTION_PORT"
  [[ "$SUBSCRIPTION_PORT" != "$PANEL_PORT" ]] || fail "Secondary subscription port must differ from the primary Panel port."
fi

# Existing Compose installs may be upgraded in place. A recognized legacy
# release-based install is eligible for a fresh Compose conversion only when its
# configured SQLite file is positively confirmed absent. Unknown layouts,
# existing DB files and remote DBs are never auto-migrated.
if [[ -f "$ENV_FILE" && "$CLEAN_INSTALL" != true ]]; then
  if [[ -f "$COMPOSE_FILE" ]]; then
    grep -Eq '(idontpanel|idont)/panel' "$COMPOSE_FILE" || fail "Existing Compose deployment is not a IDONT PANEL local-source deployment. Automatic replacement is blocked to protect the existing stack."
    grep -Fq "$DATA_DIR" "$COMPOSE_FILE" || fail "Existing Compose data path differs from configured DATA_DIR ($DATA_DIR). Refusing to start an empty database volume."
    EXISTING_INSTALL=true
    if [[ "$PANEL_PORT_SET" != true ]]; then
      EXISTING_PORT="$(sed -nE 's/^[[:space:]]*UVICORN_PORT[[:space:]]*=[[:space:]]*([0-9]+).*$/\1/p' "$ENV_FILE" | tail -n1)"
      [[ -z "$EXISTING_PORT" ]] || PANEL_PORT="$EXISTING_PORT"
    fi
    if [[ -z "$SUBSCRIPTION_PORT" ]]; then
      SUBSCRIPTION_PORT="$(sed -nE 's/^[[:space:]]*IDONTPANEL_SUBSCRIPTION_PORT[[:space:]]*=[[:space:]]*"?([0-9]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
    fi
    if [[ -n "$SUBSCRIPTION_PORT" ]]; then
      [[ "$SUBSCRIPTION_PORT" =~ ^[0-9]+$ ]] && (( SUBSCRIPTION_PORT >= 1 && SUBSCRIPTION_PORT <= 65535 )) || fail "Invalid secondary subscription port: $SUBSCRIPTION_PORT"
      [[ "$SUBSCRIPTION_PORT" != "$PANEL_PORT" ]] || fail "Secondary subscription port must differ from the primary Panel port."
    fi
    EXISTING_CERT="$(sed -nE 's/^[[:space:]]*UVICORN_SSL_CERTFILE[[:space:]]*=[[:space:]]*"?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
    EXISTING_KEY="$(sed -nE 's/^[[:space:]]*UVICORN_SSL_KEYFILE[[:space:]]*=[[:space:]]*"?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
    if [[ -n "$EXISTING_CERT" && -n "$EXISTING_KEY" ]]; then EXISTING_TLS=true; fi
    EXISTING_URL="$(sed -nE 's/^[[:space:]]*SQLALCHEMY_DATABASE_URL[[:space:]]*=[[:space:]]*"?([^"#]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1 | tr -d '[:space:]')"
    case "$EXISTING_URL" in
      sqlite*) EXISTING_DB=sqlite ;;
      postgresql*)
        if grep -qi 'timescale' "$COMPOSE_FILE" 2>/dev/null; then EXISTING_DB=timescaledb; else EXISTING_DB=postgresql; fi ;;
      mysql*)
        if grep -qi 'mariadb' "$COMPOSE_FILE" 2>/dev/null; then EXISTING_DB=mariadb; else EXISTING_DB=mysql; fi ;;
      *) fail "Cannot safely identify the existing database from $ENV_FILE" ;;
    esac
    if [[ -n "$DATABASE_KIND" && "$DATABASE_KIND" != "$EXISTING_DB" ]]; then
      fail "Existing installation uses $EXISTING_DB. Database switching is blocked to protect data. Use a dedicated migration/restore procedure."
    fi
    DATABASE_KIND="$EXISTING_DB"
    EXISTING_NAME="$(sed -nE 's/^[[:space:]]*DB_NAME[[:space:]]*=[[:space:]]*"?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
    EXISTING_USER="$(sed -nE 's/^[[:space:]]*DB_USER[[:space:]]*=[[:space:]]*"?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
    [[ -z "$EXISTING_NAME" ]] || DB_NAME="$EXISTING_NAME"
    [[ -z "$EXISTING_USER" ]] || DB_USER="$EXISTING_USER"
    [[ "$DB_NAME" =~ ^[A-Za-z0-9_]+$ && "$DB_USER" =~ ^[A-Za-z0-9_]+$ ]] || fail "Existing DB_NAME/DB_USER contains unsupported characters"
  else
    LEGACY_RELEASE_FOUND=false
    if [[ -d "$APP_DIR/releases" ]] && \
       find "$APP_DIR/releases" -mindepth 2 -maxdepth 2 -type f -name main.py -print -quit | grep -q . && \
       find "$APP_DIR/releases" -mindepth 2 -maxdepth 2 -type f -name pyproject.toml -print -quit | grep -q .; then
      LEGACY_RELEASE_FOUND=true
    fi
    if [[ "$LEGACY_RELEASE_FOUND" != true ]]; then
      # A prior Pro installer can stop after acme.sh installs the certificate but
      # before configure_env/write_compose. In that exact state APP_DIR contains
      # only the untouched upstream .env.example seed. Resume it in place; do not
      # quarantine it again or mistake it for an unknown legacy application.
      if [[ -f "$ENV_FILE" && ! -e "$APP_DIR/main.py" && ! -e "$APP_DIR/pyproject.toml" && \
            ! -e "$APP_DIR/Dockerfile" && ! -d "$APP_DIR/releases" ]] && \
         cmp -s "$ENV_FILE" "$SOURCE_DIR/.env.example" && \
         ! find "$DATA_DIR" -maxdepth 4 -type f \
             \( -name 'db.sqlite3' -o -name '*.sqlite' -o -name '*.sqlite3' \) \
             -print -quit 2>/dev/null | grep -q .; then
        INTERRUPTED_BOOTSTRAP=true
        log "Detected an interrupted IDONT PANEL bootstrap (seed .env only, no Panel source/Compose/database). Resuming without moving existing data or certificates."
      else
        fail "Unrecognized non-Compose installation at $APP_DIR. No files were changed; inspect it or create a manual backup before proceeding."
      fi
    fi
    if [[ "$INTERRUPTED_BOOTSTRAP" != true ]]; then
    LEGACY_INSTALL=true
    LEGACY_PORT="$(sed -nE 's/^[[:space:]]*UVICORN_PORT[[:space:]]*=[[:space:]]*([0-9]+).*$/\1/p' "$ENV_FILE" | tail -n1)"
    if [[ "$PANEL_PORT_SET" != true && "$LEGACY_PORT" =~ ^[0-9]+$ ]]; then PANEL_PORT="$LEGACY_PORT"; fi

    LEGACY_DB_INFO="$(python3 - "$ENV_FILE" <<'PYDB'
import re, sys
from urllib.parse import urlsplit
from pathlib import Path
text = Path(sys.argv[1]).read_text(errors="replace")
match = re.search(r'^\s*SQLALCHEMY_DATABASE_URL\s*=\s*[\"\']?([^\"\'\n#]+)', text, re.M)
if not match:
    print("missing\t")
    raise SystemExit
value = match.group(1).strip()
u = urlsplit(value)
if not u.scheme.startswith("sqlite"):
    print(f"{u.scheme or 'unknown'}\t")
    raise SystemExit
# SQLAlchemy absolute SQLite URLs use four slashes after the scheme separator;
# urlsplit exposes that path with a double leading slash.
if not u.path.startswith("//"):
    print(f"{u.scheme}\trelative")
else:
    print(f"{u.scheme}\t{u.path[1:]}")
PYDB
)"
    IFS=$'\t' read -r LEGACY_DB_SCHEME LEGACY_DB_PATH <<< "$LEGACY_DB_INFO"
    [[ "$LEGACY_DB_SCHEME" == sqlite* ]] || fail "Legacy install uses '${LEGACY_DB_SCHEME:-unknown}' rather than SQLite. Automatic fresh conversion is blocked; migrate/backup that database explicitly first."
    [[ -n "$LEGACY_DB_PATH" && "$LEGACY_DB_PATH" != relative ]] || fail "Legacy SQLite URL is relative or ambiguous. Refusing to guess its database location."
    LEGACY_DB_PATH="$(realpath -m -- "$LEGACY_DB_PATH")"
    DATA_DIR_REAL="$(realpath -m -- "$DATA_DIR")"
    [[ "$LEGACY_DB_PATH" == "$DATA_DIR_REAL/"* ]] || fail "Legacy SQLite database path is outside DATA_DIR ($LEGACY_DB_PATH). Dedicated migration is required."
    [[ ! -e "$LEGACY_DB_PATH" ]] || fail "Legacy SQLite database exists at $LEGACY_DB_PATH. Automatic conversion is blocked to protect data; create and verify a database backup and use a dedicated migration."

    LEGACY_ENV_DETAILS="$(python3 - "$ENV_FILE" <<'PYENV'
import re, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(errors="replace")
def value(name):
    m = re.search(r'^\s*' + re.escape(name) + r'\s*=\s*(.*?)\s*$', text, re.M)
    if not m:
        return ""
    v = m.group(1).strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v
print(value("CUSTOM_TEMPLATES_DIRECTORY") + "\t" + value("LOG_LEVEL"))
PYENV
)"
    IFS=$'\t' read -r LEGACY_CUSTOM_TEMPLATES LEGACY_LOG_LEVEL <<< "$LEGACY_ENV_DETAILS"
    if [[ -n "$LEGACY_CUSTOM_TEMPLATES" ]]; then
      [[ "$LEGACY_CUSTOM_TEMPLATES" = /* && "$LEGACY_CUSTOM_TEMPLATES" != *[[:space:]]* ]] || fail "Legacy CUSTOM_TEMPLATES_DIRECTORY is relative or contains unsupported whitespace; dedicated migration is required."
      LEGACY_CUSTOM_REAL="$(realpath -m -- "$LEGACY_CUSTOM_TEMPLATES")"
      if [[ "$LEGACY_CUSTOM_REAL" == "$DATA_DIR_REAL/"* ]]; then
        LEGACY_TEMPLATE_REL="${LEGACY_CUSTOM_REAL#"$DATA_DIR_REAL"/}"
      elif [[ "$LEGACY_CUSTOM_REAL" == /var/lib/pasarguard/* ]]; then
        LEGACY_TEMPLATE_REL="${LEGACY_CUSTOM_REAL#/var/lib/pasarguard/}"
      else
        fail "Legacy custom templates are outside the preserved DATA_DIR ($LEGACY_CUSTOM_REAL). Move them into $DATA_DIR/templates or use a dedicated migration before proceeding."
      fi
      [[ -d "$DATA_DIR_REAL/$LEGACY_TEMPLATE_REL" ]] || fail "Configured legacy custom templates directory is missing: $DATA_DIR_REAL/$LEGACY_TEMPLATE_REL"
      LEGACY_TEMPLATES_CONTAINER_PATH="/var/lib/pasarguard/$LEGACY_TEMPLATE_REL"
    elif [[ -d "$DATA_DIR_REAL/templates" ]]; then
      LEGACY_TEMPLATES_CONTAINER_PATH="/var/lib/pasarguard/templates"
    fi
    case "${LEGACY_LOG_LEVEL^^}" in CRITICAL|ERROR|WARNING|INFO|DEBUG) ;; *) LEGACY_LOG_LEVEL="" ;; esac

    # Do not move a live release tree. This also intentionally ignores separate
    # PasarGuard Node containers/services, which do not execute from this Panel path.
    python3 - "$APP_DIR" <<'PYPROC' || fail "A process appears to be running from the legacy Panel release tree. Stop it cleanly before migration."
import os, sys
root = os.path.realpath(sys.argv[1])
for entry in os.scandir('/proc'):
    if not entry.name.isdigit():
        continue
    try:
        pid = int(entry.name)
        if pid == os.getpid():
            continue
        raw = open(f'/proc/{pid}/cmdline', 'rb').read().replace(b'\0', b' ').decode(errors='ignore')
        cwd = os.path.realpath(f'/proc/{pid}/cwd')
        if (root + os.sep + 'releases') in raw or (cwd.startswith(root + os.sep) and any(x in raw.lower() for x in ('python', 'uvicorn', 'gunicorn'))):
            print(f'PID {pid}: {raw[:240]}')
            raise SystemExit(1)
    except (FileNotFoundError, PermissionError, ProcessLookupError, NotADirectoryError):
        pass
PYPROC
    if command -v systemctl >/dev/null 2>&1; then
      mapfile -t UNIT_FILES < <(systemctl list-unit-files --type=service --no-legend 2>/dev/null | awk '{print $1}')
      for unit in "${UNIT_FILES[@]}"; do
        case "$unit" in
          pasarguard.service|pasarguard-panel.service|idontpanel.service|idontpanel-panel.service)
            unit_state="$(systemctl is-active "$unit" 2>/dev/null || true)"
            [[ "$unit_state" != active ]] || fail "Legacy Panel service $unit is active. Stop it cleanly before migration."
            ;;
        esac
        [[ -n "$unit" ]] || continue
        unit_exec="$(systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
        [[ "$unit_exec" == *"$APP_DIR"* ]] && fail "Service $unit references the legacy Panel path. Disable/stop it and retry; no files were changed."
      done
    fi
    if command -v docker >/dev/null 2>&1; then
      docker info >/dev/null 2>&1 || fail "Docker CLI is installed but the daemon is unavailable. The installer cannot verify whether containers use the legacy paths; start Docker and retry."
      mapfile -t CONTAINER_IDS < <(docker ps -aq 2>/dev/null)
      for container_id in "${CONTAINER_IDS[@]}"; do
        [[ -n "$container_id" ]] || continue
        while IFS= read -r mount_source; do
          [[ -n "$mount_source" ]] || continue
          mount_real="$(realpath -m -- "$mount_source")"
          case "$mount_real" in
            "$APP_DIR_REAL"|"$APP_DIR_REAL"/*|"$DATA_DIR_REAL"|"$DATA_DIR_REAL"/*)
              container_name="$(docker inspect -f '{{.Name}}' "$container_id" 2>/dev/null | sed 's#^/##')"
              fail "Container $container_name mounts the legacy Panel app/data path ($mount_real). Stop and inspect it before migration; no containers are changed."
              ;;
          esac
        done < <(docker inspect -f '{{range .Mounts}}{{println .Source}}{{end}}' "$container_id" 2>/dev/null || true)
      done
    fi
    log "Recognized legacy Release-based Panel installation. Its configured SQLite file is absent; the installer can preserve the old tree and create a fresh database."
    fi
  fi
fi

[[ "$PANEL_PORT" =~ ^[0-9]+$ ]] && (( PANEL_PORT >= 1 && PANEL_PORT <= 65535 )) \
  || fail "Invalid panel port in installer arguments or existing Panel environment: $PANEL_PORT"

if [[ -z "$DATABASE_KIND" ]]; then
  if [[ "$ASSUME_YES" == true ]]; then fail "Non-interactive install requires --database sqlite|mysql|mariadb|postgresql|timescaledb"; fi
  cat <<'MENU'

Choose the database engine for IDONT PANEL Panel:
  1) SQLite       - lightweight, no separate DB container
  2) MySQL        - MySQL server
  3) MariaDB      - MariaDB LTS server
  4) PostgreSQL   - PostgreSQL + PgBouncer
  5) TimescaleDB  - TimescaleDB + PgBouncer (recommended for time-series)
MENU
  read -r -p "Database [1-5, default 1]: " DB_CHOICE
  case "${DB_CHOICE:-1}" in
    1) DATABASE_KIND=sqlite ;;
    2) DATABASE_KIND=mysql ;;
    3) DATABASE_KIND=mariadb ;;
    4) DATABASE_KIND=postgresql ;;
    5) DATABASE_KIND=timescaledb ;;
    *) fail "Invalid database selection" ;;
  esac
fi
case "$DATABASE_KIND" in sqlite|mysql|mariadb|postgresql|timescaledb) ;; *) fail "Unsupported database: $DATABASE_KIND" ;; esac

# SSL selection follows the official PasarGuard install contract: --ssl opens
# the interactive wizard; --no-ssl is the explicit opt-out. --yes confirms only
# destructive actions and MUST NOT silently disable TLS or skip the SSL wizard.
# A Clean Install is a genuinely fresh deployment, so it must ask again even if
# the installation being erased previously had certificates configured.
if [[ -z "$SSL_MODE" ]]; then
  if [[ "$CLEAN_INSTALL" != true && "$EXISTING_INSTALL" == true && "$EXISTING_TLS" == true ]]; then
    if [[ "$ASSUME_YES" == true ]]; then
      SSL_MODE=preserve
    elif [[ -t 0 ]]; then
      read -r -p "Existing HTTPS configuration found. Preserve it? [Y/n] " KEEP_TLS
      if [[ ! "$KEEP_TLS" =~ ^[Nn]$ ]]; then SSL_MODE=preserve; fi
    fi
  fi
  if [[ -z "$SSL_MODE" ]]; then
    if [[ ! -t 0 ]]; then
      fail "SSL choice is required in non-interactive mode. Pass --ssl-domain DOMAIN, --ssl-ip ADDRESS, or explicitly --no-ssl. --yes does not choose an SSL mode."
    fi
    cat <<'SSL'

Choose SSL setup method for panel installation:
  1) Let's Encrypt Domain certificate
  2) Let's Encrypt IP certificate (short-lived)
  3) Custom certificate + key paths
  4) No SSL
Port 80 (or configured --ssl-http-port) must be reachable for Let's Encrypt.
SSL
    read -r -p "Select SSL option [1-4] (default: 1): " SSL_CHOICE
    SSL_CHOICE="${SSL_CHOICE:-1}"
    case "$SSL_CHOICE" in
      1)
        SSL_MODE=domain
        while [[ -z "$SSL_DOMAIN" ]]; do
          read -r -p "Enter domain for SSL certificate (example: panel.example.com): " SSL_DOMAIN
          SSL_DOMAIN="${SSL_DOMAIN// /}"
          [[ -n "$SSL_DOMAIN" ]] || { warn "Domain cannot be empty."; continue; }
          [[ "$SSL_DOMAIN" =~ ^([A-Za-z0-9](-*[A-Za-z0-9])*\.)+(xn--[a-z0-9]{2,}|[A-Za-z]{2,})$ ]] || { warn "Invalid domain format: $SSL_DOMAIN"; SSL_DOMAIN=""; }
        done
        read -r -p "Enter HTTP port for SSL verification (default: 80): " SSL_HTTP_PORT; SSL_HTTP_PORT="${SSL_HTTP_PORT:-80}"
        ;;
      2)
        SSL_MODE=ip
        DETECTED_IPV4="$(curl -4 -fsS --max-time 5 https://api4.ipify.org 2>/dev/null | tr -d '[:space:]' || true)"
        if [[ -n "$DETECTED_IPV4" ]]; then read -r -p "Enter IPv4 for SSL certificate (default: ${DETECTED_IPV4}): " SSL_IP; SSL_IP="${SSL_IP:-$DETECTED_IPV4}";
        else read -r -p "Enter IPv4 for SSL certificate: " SSL_IP; fi
        read -r -p "Enter IPv6 for SSL certificate (optional, press Enter to skip): " SSL_IPV6
        read -r -p "Enter HTTP port for SSL verification (default: 80): " SSL_HTTP_PORT; SSL_HTTP_PORT="${SSL_HTTP_PORT:-80}"
        ;;
      3)
        SSL_MODE=custom
        read -r -p "Enter full path to certificate file (crt/pem/fullchain): " CUSTOM_CERT
        read -r -p "Enter full path to private key file (key/pem): " CUSTOM_KEY
        read -r -p "Is this certificate from a public CA? [Y/n]: " CUSTOM_CA_CHOICE
        CUSTOM_CA_TYPE=public; [[ -n "$CUSTOM_CA_CHOICE" && ! "$CUSTOM_CA_CHOICE" =~ ^[Yy]$ ]] && CUSTOM_CA_TYPE=private
        ;;
      4) SSL_MODE=local ;;
      *) fail "Invalid SSL selection" ;;
    esac
  fi
fi

[[ "$SSL_HTTP_PORT" =~ ^[0-9]+$ ]] && (( SSL_HTTP_PORT >= 1 && SSL_HTTP_PORT <= 65535 )) || fail "Invalid SSL challenge port"
if [[ "$SSL_MODE" == domain ]]; then
  [[ "$SSL_DOMAIN" =~ ^([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$ ]] || fail "Invalid domain name"
elif [[ "$SSL_MODE" == ip ]]; then
  [[ "$SSL_IP" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || fail "A valid public IPv4 address is required"
  IFS='.' read -r -a IP_OCTETS <<< "$SSL_IP"
  for octet in "${IP_OCTETS[@]}"; do (( 10#$octet <= 255 )) || fail "Invalid IPv4 address: $SSL_IP"; done
  if [[ -n "$SSL_IPV6" && "$SSL_IPV6" != *:* ]]; then fail "Invalid IPv6 address"; fi
elif [[ "$SSL_MODE" == custom ]]; then
  [[ -s "$CUSTOM_CERT" && -r "$CUSTOM_CERT" ]] || fail "Certificate file missing/unreadable"
  [[ -s "$CUSTOM_KEY" && -r "$CUSTOM_KEY" ]] || fail "Private key file missing/unreadable"
  openssl x509 -in "$CUSTOM_CERT" -noout >/dev/null 2>&1 || fail "Certificate is not a valid X.509 certificate"
  openssl pkey -in "$CUSTOM_KEY" -noout >/dev/null 2>&1 || fail "Private key is invalid"
  CERT_PUB="$(openssl x509 -in "$CUSTOM_CERT" -pubkey -noout | openssl pkey -pubin -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
  KEY_PUB="$(openssl pkey -in "$CUSTOM_KEY" -pubout -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
  [[ "$CERT_PUB" == "$KEY_PUB" ]] || fail "Certificate and private key do not match"
fi

[[ -r /etc/os-release ]] || fail "Cannot identify Linux distribution"
. /etc/os-release
case "${ID:-}:${ID_LIKE:-}" in
  ubuntu:*|debian:*|*:*debian*) PACKAGE_FAMILY=debian ;;
  rhel:*|rocky:*|almalinux:*|ol:*|centos:*|fedora:*|*:*rhel*|*:*fedora*) PACKAGE_FAMILY=rpm ;;
  *) fail "Unsupported OS: ${PRETTY_NAME:-unknown}. Supported: Ubuntu/Debian and RHEL-family." ;;
esac
command -v systemctl >/dev/null 2>&1 || fail "systemd is required"

if [[ "$ASSUME_YES" != true ]]; then
  cat <<SUMMARY

Installation plan:
  Panel source: $SOURCE_DIR
  Install path: $APP_DIR
  Data path:    $DATA_DIR
  Database:     $DATABASE_KIND
  Port:         $PANEL_PORT
  HTTPS mode:   $SSL_MODE
  Legacy mode:  $LEGACY_INSTALL

Panel source and database will be built/launched together using Docker Compose.
if [[ "$LEGACY_INSTALL" == true ]]; then
  echo "Legacy release tree will be backed up, checksum-verified and quarantined (not deleted)."
  echo "Legacy SQLite file was not found at: $LEGACY_DB_PATH"
fi
SUMMARY
  read -r -p "Start installation? [y/N] " CONFIRM
  [[ "$CONFIRM" =~ ^[Yy]$ ]] || fail "Installation cancelled"
fi

if [[ "$CLEAN_INSTALL" == true ]]; then
  case "$SOURCE_DIR/" in "$APP_DIR/"*|"$DATA_DIR/"*) fail "The release source must be outside APP_DIR and DATA_DIR for Clean Install." ;; esac
  [[ "$APP_DIR" != "/" && "$DATA_DIR" != "/" && "$APP_DIR" != "$DATA_DIR" ]] || fail "Refusing unsafe clean-install paths."
  [[ "$APP_DIR" == /opt/* && "$DATA_DIR" == /var/lib/* ]] || fail "Clean-install paths must remain under /opt and /var/lib."
  if [[ -f "$COMPOSE_FILE" ]] && command -v docker >/dev/null 2>&1; then
    docker compose -f "$COMPOSE_FILE" -p "$APP_NAME" down --remove-orphans --volumes || fail "Could not stop/remove the existing Panel stack; refusing to erase its files."
  fi
  rm -rf -- "$APP_DIR" "$DATA_DIR"
  rm -f -- /usr/local/bin/idontpanel
  install -d -m 0755 "$APP_DIR" "$DATA_DIR"
  ENV_FILE="$APP_DIR/.env"
  COMPOSE_FILE="$APP_DIR/docker-compose.yml"
  EXISTING_INSTALL=false
  log "Clean reset completed after all choices were confirmed. Starting a fresh deployment."
fi

port_is_listening(){
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -H -ltn 2>/dev/null | awk -v suffix=":${port}" '$4 ~ (suffix "$") {found=1} END {exit found ? 0 : 1}'
  elif command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1
  elif command -v python3 >/dev/null 2>&1; then
    python3 - "$port" <<'PYPORT'
import socket, sys
port = int(sys.argv[1])
for fam, addr in ((socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::")):
    try:
        s = socket.socket(fam, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((addr, port))
    except OSError as e:
        if fam == socket.AF_INET6 and e.errno in (97, 99): continue  # no IPv6
        sys.exit(0)  # busy
    finally:
        s.close()
sys.exit(1)
PYPORT
  else
    return 1
  fi
}

# Describes who owns a listening port and records how it can be stopped safely.
inspect_port_owner(){
  local port="$1" pid="" cid="" unit="" name=""
  OWNER_KIND=unknown; OWNER_ID=""; OWNER_LABEL="unknown process"
  if command -v docker >/dev/null 2>&1; then
    cid="$(docker ps -q --filter "publish=${port}" 2>/dev/null | head -n1 || true)"
  fi
  if [[ -z "$cid" ]]; then
    if command -v ss >/dev/null 2>&1; then
      pid="$(ss -H -ltnp "sport = :${port}" 2>/dev/null | grep -o 'pid=[0-9]*' | head -n1 | cut -d= -f2 || true)"
    elif command -v lsof >/dev/null 2>&1; then
      pid="$(lsof -t -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null | head -n1 || true)"
    fi
    [[ -n "$pid" ]] || pid="$(port_pids "$port" | head -n1 || true)"
    [[ -n "$pid" ]] || return 0
    name="$(cat "/proc/$pid/comm" 2>/dev/null || echo '?')"
    # Host-network containers have no published port; find them through cgroups.
    cid="$(grep -oE '(docker[-/])[0-9a-f]{64}' "/proc/$pid/cgroup" 2>/dev/null | grep -oE '[0-9a-f]{64}' | head -n1 || true)"
  fi
  if [[ -n "$cid" ]]; then
    OWNER_KIND=container; OWNER_ID="$cid"
    OWNER_LABEL="Docker container $(docker inspect -f '{{.Name}} (image {{.Config.Image}})' "$cid" 2>/dev/null | sed 's#^/##' || echo "$cid")"
    return 0
  fi
  unit="$(grep -oE '[^/]+\.service' "/proc/$pid/cgroup" 2>/dev/null | tail -n1 || true)"
  case "$name:$unit:$pid" in
    sshd*:*|*:ssh.service:*|*:sshd.service:*|*:docker.service:*|*:containerd.service:*|*:*:1)
      OWNER_KIND=protected; OWNER_LABEL="$name (PID $pid, system service)"; return 0 ;;
  esac
  if [[ -n "$unit" && "$unit" != user@*.service ]]; then
    OWNER_KIND=service; OWNER_ID="$unit"; OWNER_LABEL="systemd service $unit ($name, PID $pid)"
  else
    OWNER_KIND=process; OWNER_ID="$pid"; OWNER_LABEL="process $name (PID $pid)"
  fi
}

# Collects every PID listening on a TCP port.
port_pids(){
  local port="$1"
  { ss -H -ltnp "sport = :${port}" 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2
    lsof -t -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null
    fuser "${port}/tcp" 2>/dev/null | tr -s ' ' '\n'
    command -v python3 >/dev/null 2>&1 && python3 - "$port" <<'PYPID'
import os, sys
port = int(sys.argv[1]); inodes = set()
for f in ("/proc/net/tcp", "/proc/net/tcp6"):
    try: lines = open(f).read().splitlines()[1:]
    except OSError: continue
    for l in lines:
        c = l.split()
        if c[3] == "0A" and int(c[1].rsplit(":", 1)[1], 16) == port: inodes.add(c[9])
for pid in filter(str.isdigit, os.listdir("/proc")):
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            t = os.readlink(f"/proc/{pid}/fd/{fd}")
            if t.startswith("socket:[") and t[8:-1] in inodes: print(pid); break
    except OSError: pass
PYPID
  } | grep -E '^[0-9]+$' | sort -un || true
}

# Stops the owner without deleting any files, volumes or databases.
stop_port_owner(){
  local port="$1" _ pid sock
  case "$OWNER_KIND" in
    container)
      docker update --restart=no "$OWNER_ID" >/dev/null 2>&1 || true
      docker stop -t 10 "$OWNER_ID" >/dev/null 2>&1 || docker kill "$OWNER_ID" >/dev/null 2>&1 || true ;;
    service)
      sock="${OWNER_ID%.service}.socket"
      systemctl stop "$sock" >/dev/null 2>&1 || true
      systemctl disable --now "$OWNER_ID" >/dev/null 2>&1 || systemctl stop "$OWNER_ID" >/dev/null 2>&1 || true ;;
    process)
      for pid in $(port_pids "$port"); do kill "$pid" >/dev/null 2>&1 || true; done ;;
  esac
  for _ in 1 2 3 4 5 6; do port_is_listening "$port" || return 0; sleep 1; done
  # Last resort: force-kill whatever still holds the port (never PID 1, sshd or dockerd).
  for pid in $(port_pids "$port"); do
    case "$(cat "/proc/$pid/comm" 2>/dev/null)" in sshd*|dockerd|containerd*|systemd) continue ;; esac
    [[ "$pid" != 1 ]] && kill -9 "$pid" >/dev/null 2>&1 || true
  done
  for _ in 1 2 3 4 5; do port_is_listening "$port" || return 0; sleep 1; done
  return 1
}

# A replacement Panel port must be valid, free and unused by this installation.
panel_port_is_usable(){
  local candidate="$1" reserved
  [[ "$candidate" =~ ^[1-9][0-9]{0,4}$ ]] && (( candidate <= 65535 )) || { warn "Invalid port: $candidate"; return 1; }
  for reserved in "$SUBSCRIPTION_PORT" "${CHECK_PORTS[@]:1}"; do
    [[ -z "$reserved" || "$candidate" != "$reserved" ]] || { warn "Port $candidate is reserved by this installation."; return 1; }
  done
  ! port_is_listening "$candidate" || { warn "Port $candidate is also in use."; return 1; }
}

# Picks the next free port above the busy one (Panel port fallback only).
pick_free_panel_port(){
  local c="$1"
  for ((c=c+1; c<=65535; c++)); do
    panel_port_is_usable "$c" 2>/dev/null && { echo "$c"; return 0; }
  done
  return 1
}

# Frees a busy port automatically: stops the owner (no data is deleted).
# Set IDONT_AUTO_FREE_PORTS=false to get the old interactive behaviour.
# $2 is "panel" when a different Panel port may be used if the owner is protected.
resolve_busy_port(){
  local port="$1" role="$2" attempt choice new_port confirm
  local interactive=false
  [[ "${IDONT_AUTO_FREE_PORTS:-true}" == false && -t 0 && "$ASSUME_YES" != true ]] && interactive=true
  if [[ "$interactive" == true ]]; then
    while port_is_listening "$port"; do
      inspect_port_owner "$port"
      warn "Port $port is in use by: $OWNER_LABEL"
      echo "  1) Stop it and use port $port"; [[ "$role" != panel ]] || echo "  2) Use another Panel port"; echo "  0) Cancel"
      read -r -p "Choice [0]: " choice || choice=0
      case "${choice:-0}" in
        1) [[ "$OWNER_KIND" != unknown && "$OWNER_KIND" != protected ]] || { warn "Cannot stop this owner."; continue; }
           read -r -p "Stop $OWNER_LABEL ? Type yes: " confirm || confirm=""
           [[ "$confirm" == yes ]] && { stop_port_owner "$port" || warn "Port $port is still busy."; } ;;
        2) [[ "$role" == panel ]] || { warn "Invalid choice."; continue; }
           read -r -p "New Panel port: " new_port || fail "Installation cancelled"
           if panel_port_is_usable "$new_port"; then PANEL_PORT="$new_port"; PANEL_PORT_SET=true; return 0; fi ;;
        *) fail "Installation cancelled" ;;
      esac
    done
    log "Port $port is free."; return 0
  fi
  for attempt in 1 2 3; do
    port_is_listening "$port" || { log "Port $port is free."; return 0; }
    inspect_port_owner "$port"
    warn "Port $port is in use by: $OWNER_LABEL - freeing it automatically (attempt $attempt)."
    if [[ "$OWNER_KIND" == unknown ]]; then
      # Owner not identifiable (e.g. no permission info): try killing by port.
      OWNER_KIND=process
    fi
    if [[ "$OWNER_KIND" == protected ]]; then
      break
    fi
    stop_port_owner "$port" && { log "Port $port was freed."; return 0; }
  done
  port_is_listening "$port" || { log "Port $port is free."; return 0; }
  if [[ "$role" == panel ]]; then
    new_port="$(pick_free_panel_port "$port")" || fail "Port $port could not be freed and no free alternative port was found."
    warn "Port $port could not be freed; installing the Panel on free port $new_port instead."
    PANEL_PORT="$new_port"; PANEL_PORT_SET=true
    CHECK_PORTS[0]="$new_port"
    return 0
  fi
  fail "Port $port is held by $OWNER_LABEL and could not be freed automatically."
}

if [[ "$EXISTING_INSTALL" != true ]]; then
  CHECK_PORTS=("$PANEL_PORT")
  case "$DATABASE_KIND" in
    mysql|mariadb) CHECK_PORTS+=(3306) ;;
    postgresql|timescaledb) CHECK_PORTS+=(5432 6432 8010) ;;
  esac
  if [[ "$SSL_MODE" == domain || "$SSL_MODE" == ip ]]; then CHECK_PORTS+=("$SSL_HTTP_PORT"); fi
  [[ -z "$SUBSCRIPTION_PORT" ]] || CHECK_PORTS+=("$SUBSCRIPTION_PORT")
  for port in "${CHECK_PORTS[@]}"; do
    if port_is_listening "$port"; then
      role=other; [[ "$port" != "$PANEL_PORT" ]] || role=panel
      resolve_busy_port "$port" "$role"
    fi
  done
fi

apt_metadata_is_fresh(){
  local max_age_minutes="${IDONT_APT_METADATA_MAX_AGE_MINUTES:-240}"
  local newest=0 now
  [[ -d /var/lib/apt/lists ]] || return 1
  now="$(date +%s)"
  while IFS= read -r -d '' file; do
    [[ -f "$file" ]] || continue
    local mtime
    mtime="$(stat -c %Y "$file" 2>/dev/null || echo 0)"
    (( mtime > newest )) && newest="$mtime"
  done < <(find /var/lib/apt/lists -maxdepth 1 -type f ! -name 'lock' -print0 2>/dev/null)
  (( newest > 0 && now - newest <= max_age_minutes * 60 ))
}

apt_update_if_stale(){
  local reason="${1:-APT package metadata is missing or older than four hours}"
  if apt_metadata_is_fresh; then
    log "APT package lists are fresh; skipping apt-get update."
    return 0
  fi
  log "$reason."
  if [[ -t 0 ]]; then
    local answer
    read -r -p "APT repository metadata needs refreshing. Run 'apt-get update' now? [y/N] " answer
    [[ "$answer" =~ ^[Yy]$ ]] || { log "APT refresh declined; continuing with the existing package lists. Package installation may fail if they are too old."; return 2; }
  else
    log "No interactive terminal; skipping optional APT refresh and continuing with existing package lists."
    return 2
  fi
  if apt-get update; then
    install -d -m 0755 /var/lib/idontpanel-install
    touch /var/lib/idontpanel-install/apt-update.stamp
    log "APT repository metadata refreshed successfully."
    return 0
  fi
  log "APT update failed. Installation will not stop here; package installation will be attempted with existing metadata."
  return 2
}

apt_install_packages(){
  local -a packages=("$@")
  ((${#packages[@]})) || return 0
  if DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${packages[@]}"; then
    return 0
  fi
  log "Package installation failed with current APT metadata."
  if [[ -t 0 ]]; then
    local answer
    read -r -p "Refresh APT repositories and retry installing ${packages[*]}? [y/N] " answer
    if [[ "$answer" =~ ^[Yy]$ ]]; then
      if apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${packages[@]}"; then
        install -d -m 0755 /var/lib/idontpanel-install
        touch /var/lib/idontpanel-install/apt-update.stamp
        return 0
      fi
    fi
  fi
  return 1
}

install_docker(){
  if [[ "$PACKAGE_FAMILY" == debian ]]; then
    export DEBIAN_FRONTEND=noninteractive
    local missing_packages=()
    local package
    for package in rsync curl ca-certificates openssl; do
      dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null | grep -qx installed || missing_packages+=("$package")
    done
    if ((${#missing_packages[@]})); then
      log "Installing missing host prerequisites: ${missing_packages[*]}"
      apt_update_if_stale "Missing host prerequisites require package metadata." || true
      apt_install_packages "${missing_packages[@]}" || fail "Could not install required host prerequisites: ${missing_packages[*]}"
    else
      log "Host prerequisites are already installed; skipping redundant APT update."
    fi
  else
    if command -v dnf >/dev/null 2>&1; then dnf install -y rsync curl ca-certificates openssl; else yum install -y rsync curl ca-certificates openssl; fi
  fi
  if ! command -v docker >/dev/null 2>&1; then
    log "Installing Docker Engine using the official Docker installation script..."
    command -v curl >/dev/null 2>&1 || { if [[ "$PACKAGE_FAMILY" == debian ]]; then apt_update_if_stale "curl is missing and must be installed." || true; apt_install_packages curl ca-certificates || fail "Could not install curl and ca-certificates."; else dnf install -y curl ca-certificates || yum install -y curl ca-certificates; fi; }
    curl -fsSL --retry 3 https://get.docker.com -o /tmp/idontpanel-get-docker.sh
    bash /tmp/idontpanel-get-docker.sh
    rm -f /tmp/idontpanel-get-docker.sh
  fi
  systemctl enable --now docker
  docker compose version >/dev/null 2>&1 || {
    log "Installing Docker Compose v2 plugin..."
    if [[ "$PACKAGE_FAMILY" == debian ]]; then
      apt_update_if_stale "Docker Compose plugin is missing and may need fresh package metadata." || true
      apt_install_packages docker-compose-plugin || apt_install_packages docker-compose-v2 || fail "Could not install Docker Compose plugin."
    else dnf install -y docker-compose-plugin || yum install -y docker-compose-plugin; fi
  }
  docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is unavailable"
}

# A recognized legacy Release tree is backed up and verified before it is moved.
# The old directory is retained under a timestamped quarantine name; the data
# directory (including templates) remains in place and is also in the archive.
if [[ "$LEGACY_INSTALL" == true ]]; then
  MIGRATION_STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
  LEGACY_QUARANTINE="${APP_DIR}.legacy-${MIGRATION_STAMP}"
  LEGACY_ARCHIVE_DIR="${BACKUP_ROOT}/legacy-${MIGRATION_STAMP}"
  [[ ! -e "$LEGACY_QUARANTINE" && ! -e "$LEGACY_ARCHIVE_DIR" ]] || fail "Legacy backup/quarantine destination already exists; refusing to overwrite it."
  [[ -d "$DATA_DIR" ]] || fail "Legacy DATA_DIR $DATA_DIR does not exist; refusing to create a partial backup."
  case "$SOURCE_DIR/" in "$APP_DIR/"*) fail "Panel source directory is inside the legacy install path. Extract the new source bundle elsewhere and retry." ;; esac
  install -d -m 0700 "$LEGACY_ARCHIVE_DIR"
  LEGACY_ARCHIVE="${LEGACY_ARCHIVE_DIR}/idontpanel-legacy.tar.gz"
  SOURCE_SIZE_KB="$(du -sk "$APP_DIR" "$DATA_DIR" | awk '{total += $1} END {print total + 0}')"
  AVAILABLE_KB="$(df -Pk "$LEGACY_ARCHIVE_DIR" | awk 'NR==2 {print $4}')"
  REQUIRED_KB=$(( SOURCE_SIZE_KB + SOURCE_SIZE_KB / 20 + 65536 ))
  [[ "$AVAILABLE_KB" =~ ^[0-9]+$ ]] || fail "Could not determine free space for the legacy backup."
  (( AVAILABLE_KB >= REQUIRED_KB )) || fail "Insufficient free space for a safe legacy backup (need approximately $((REQUIRED_KB / 1024)) MiB, have $((AVAILABLE_KB / 1024)) MiB). Original installation was not moved."
  log "Creating a full legacy backup before changing the installation..."
  tar --numeric-owner --acls --xattrs -czpf "$LEGACY_ARCHIVE" -C / "${APP_DIR#/}" "${DATA_DIR#/}"
  tar -tzf "$LEGACY_ARCHIVE" >/dev/null || fail "Legacy backup archive verification failed; original installation was not moved."
  (cd "$LEGACY_ARCHIVE_DIR" && sha256sum "$(basename "$LEGACY_ARCHIVE")" > SHA256SUMS && sha256sum -c SHA256SUMS >/dev/null) || fail "Legacy backup checksum verification failed; original installation was not moved."
  chmod 0600 "$LEGACY_ARCHIVE" "$LEGACY_ARCHIVE_DIR/SHA256SUMS"
  log "Verified legacy backup: $LEGACY_ARCHIVE"
  mv -- "$APP_DIR" "$LEGACY_QUARANTINE"
  install -d -m 0750 "$APP_DIR"
  log "Preserved old Release tree at: $LEGACY_QUARANTINE"
fi

# Host prerequisites and Docker are installed only after all choices are collected
# and, for legacy conversions, after the verified backup/quarantine operation.
install_docker

random_secret(){ openssl rand -hex 24; }
mysql_buffer_pool_size_for_ram(){
  local total_kb mb
  total_kb="$(awk '/^MemTotal:/ {print $2; exit}' /proc/meminfo 2>/dev/null || true)"
  [[ "$total_kb" =~ ^[0-9]+$ ]] || { echo 256M; return; }
  mb=$(( total_kb / 1024 / 4 / 128 * 128 ))
  (( mb < 256 )) && mb=256
  (( mb > 4096 )) && mb=4096
  echo "${mb}M"
}
MYSQL_BUFFER_POOL_SIZE="$(mysql_buffer_pool_size_for_ram)"

# The DB passwords are generated, never printed, and stored only in root-only .env.
if [[ ! -f "$ENV_FILE" ]]; then
  DB_PASSWORD="$(random_secret)"
  MYSQL_ROOT_PASSWORD="$(random_secret)"
  PGADMIN_PASSWORD="$(random_secret)"
else
  DB_PASSWORD="$(sed -nE 's/^DB_PASSWORD="?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
  MYSQL_ROOT_PASSWORD="$(sed -nE 's/^MYSQL_ROOT_PASSWORD="?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
  PGADMIN_PASSWORD="$(sed -nE 's/^PGADMIN_PASSWORD="?([^" ]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
  [[ -n "$DB_PASSWORD" ]] || DB_PASSWORD="$(random_secret)"
  [[ -n "$MYSQL_ROOT_PASSWORD" ]] || MYSQL_ROOT_PASSWORD="$(random_secret)"
  [[ -n "$PGADMIN_PASSWORD" ]] || PGADMIN_PASSWORD="$(random_secret)"
fi

install -d -m 0750 "$APP_DIR" "$DATA_DIR" "$DATA_DIR/backups"
if [[ ! -f "$ENV_FILE" ]]; then
  install -m 0600 "$SOURCE_DIR/.env.example" "$ENV_FILE"
else
  cp -a "$ENV_FILE" "$ENV_FILE.backup.$(date -u +%Y%m%d%H%M%S)"
  chmod 0600 "$ENV_FILE"
fi
# Migrate fork-owned environment keys after the .env file is present. Existing
# values win; upstream PasarGuard keys and encryption markers remain untouched.
python3 - "$ENV_FILE" <<'PYENVRENAME'
from pathlib import Path
import re,sys
p=Path(sys.argv[1]); s=p.read_text()
keys = {
  "PASARGUARDPRO_IMAGE": "IDONTPANEL_IMAGE",
  "PASARGUARDPRO_SUBSCRIPTION_PORT": "IDONTPANEL_SUBSCRIPTION_PORT",
  "PASARGUARDPRO_ACTIVE_SUBSCRIPTION_PORT": "IDONTPANEL_ACTIVE_SUBSCRIPTION_PORT",
  "PASARGUARDPRO_NETWORK_CONFIG": "IDONTPANEL_NETWORK_CONFIG",
  "PASARGUARDPRO_BRAND_NAME": "IDONTPANEL_BRAND_NAME",
  "PASARGUARDPRO_FORCE_LOCAL_BUILD": "IDONTPANEL_FORCE_LOCAL_BUILD",
  "PASARGUARDPRO_SW_MINIFY": "IDONTPANEL_SW_MINIFY",
}
for old,new in keys.items():
    if re.search(rf"(?m)^\s*{re.escape(new)}\s*=", s):
        continue
    s=re.sub(rf"(?m)^(\s*{re.escape(old)}\s*=)", new+" =", s)
p.write_text(s)
PYENVRENAME

# Create engine-specific Compose file. Topology and health ordering follow the
# official PasarGuard Compose templates; data paths and project names are forked.
write_compose(){
  local panel_service=''
  panel_service=$(cat <<YAML
services:
  pasarguard:
    container_name: idontpanel
    image: ${PANEL_IMAGE}
    pull_policy: missing
    build:
      context: ./source
      dockerfile: Dockerfile
    restart: always
    env_file: .env
    network_mode: host
    volumes:
      - ${DATA_DIR}:/var/lib/pasarguard
      - ${APP_DIR}:/opt/idontpanel
    healthcheck:
      test: ["CMD-SHELL", "curl -kfsS https://127.0.0.1:${PANEL_PORT}/health >/dev/null || curl -fsS http://127.0.0.1:${PANEL_PORT}/health >/dev/null"]
      interval: 15s
      timeout: 5s
      retries: 12
      start_period: 60s
YAML
)
  case "$DATABASE_KIND" in
    sqlite)
      printf '%s\n' "$panel_service" > "$COMPOSE_FILE"
      ;;
    postgresql|timescaledb)
      local db_service="postgresql" db_image="postgres:17"
      [[ "$DATABASE_KIND" == timescaledb ]] && db_service=timescaledb && db_image=timescale/timescaledb:latest-pg17
      cat > "$COMPOSE_FILE" <<YAML
${panel_service}
    depends_on:
      pgbouncer:
        condition: service_healthy

  ${db_service}:
    container_name: idontpanel-${db_service}
    image: ${db_image}
    restart: always
    shm_size: \${PG_SHM_SIZE:-1gb}
    command: >
      postgres -c max_connections=\${PG_MAX_CONNECTIONS:-400}
               -c shared_buffers=\${PG_SHARED_BUFFERS:-512MB}
               -c work_mem=\${PG_WORK_MEM:-16MB}
    environment:
      POSTGRES_DB: \${DB_NAME}
      POSTGRES_USER: \${DB_USER}
      POSTGRES_PASSWORD: \${DB_PASSWORD}
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - ${DATA_DIR}/${db_service}:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -q -d \${DB_NAME} -U \${DB_USER}"]
      interval: 10s
      timeout: 5s
      retries: 8
    networks: [pg_backend]

  pgbouncer:
    container_name: idontpanel-pgbouncer
    image: edoburu/pgbouncer:latest
    restart: always
    environment:
      DB_HOST: ${db_service}
      DB_PORT: 5432
      DB_USER: \${DB_USER}
      DB_PASSWORD: \${DB_PASSWORD}
      DB_NAME: \${DB_NAME}
      LISTEN_PORT: 6432
      POOL_MODE: transaction
      MAX_CLIENT_CONN: \${PG_MAX_CLIENT_CONN:-600}
      DEFAULT_POOL_SIZE: \${PG_DEFAULT_POOL_SIZE:-50}
      RESERVE_POOL_SIZE: \${PG_RESERVE_POOL_SIZE:-25}
      AUTH_TYPE: scram-sha-256
      LOG_CONNECTIONS: 0
      LOG_DISCONNECTIONS: 0
      LOG_POOLER_ERRORS: 0
      VERBOSE: 0
    ports:
      - "127.0.0.1:6432:6432"
    depends_on:
      ${db_service}:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "pgrep -f pgbouncer >/dev/null"]
      interval: 10s
      timeout: 5s
      retries: 8
      start_period: 10s
    networks: [pg_backend]

  pgadmin:
    container_name: idontpanel-pgadmin
    image: dpage/pgadmin4:latest
    restart: unless-stopped
    network_mode: host
    environment:
      PGADMIN_DEFAULT_EMAIL: \${PGADMIN_EMAIL}
      PGADMIN_DEFAULT_PASSWORD: \${PGADMIN_PASSWORD}
      PGADMIN_LISTEN_ADDRESS: 127.0.0.1
      PGADMIN_LISTEN_PORT: 8010
    volumes:
      - pgadmin:/var/lib/pgadmin
    depends_on:
      ${db_service}:
        condition: service_healthy

volumes:
  pgadmin:

networks:
  pg_backend:
    driver: bridge
YAML
      ;;
    mysql|mariadb)
      local db_service="$DATABASE_KIND" db_image="mysql:lts"
      [[ "$DATABASE_KIND" == mariadb ]] && db_image="mariadb:lts"
      local extra_mysql=""
      [[ "$DATABASE_KIND" == mysql ]] && extra_mysql=$'      - --mysqlx=OFF\n      - --innodb-buffer-pool-instances=1\n      - --skip-log-bin'
      # The official mysql image has no healthcheck.sh (that script ships only with mariadb),
      # so MySQL must be probed with mysqladmin over TCP. TCP also avoids a false "healthy"
      # while the temporary init server (skip-networking) is running. "$$" is Compose escaping for "$".
      local db_health_test='["CMD", "healthcheck.sh", "--connect", "--innodb_initialized"]'
      if [[ "$DATABASE_KIND" == mysql ]]; then
        db_health_test='["CMD-SHELL", "MYSQL_PWD=\"$$MYSQL_ROOT_PASSWORD\" mysqladmin ping -h 127.0.0.1 -P 3306 -u root --silent"]'
      fi
      cat > "$COMPOSE_FILE" <<YAML
${panel_service}
    depends_on:
      ${db_service}:
        condition: service_healthy

  ${db_service}:
    container_name: idontpanel-${db_service}
    image: ${db_image}
    restart: always
    network_mode: host
    environment:
      MYSQL_ROOT_PASSWORD: \${MYSQL_ROOT_PASSWORD}
      MYSQL_ROOT_HOST: "%"
      MYSQL_DATABASE: \${DB_NAME}
      MYSQL_USER: \${DB_USER}
      MYSQL_PASSWORD: \${DB_PASSWORD}
    command:
      - --bind-address=127.0.0.1
      - --character_set_server=utf8mb4
      - --collation_server=utf8mb4_unicode_ci
      - --host-cache-size=0
      - --innodb-open-files=1024
      - --innodb-buffer-pool-size=\${MYSQL_BUFFER_POOL_SIZE:-256M}
      - --general_log=0
      - --slow_query_log=1
      - --slow_query_log_file=/var/lib/mysql/slow.log
      - --long_query_time=2
${extra_mysql}
    volumes:
      - ${DATA_DIR}/${db_service}:/var/lib/mysql
    healthcheck:
      test: ${db_health_test}
      start_period: 15s
      interval: 10s
      timeout: 5s
      retries: 10
YAML
      ;;
  esac
}

# Generate env config while preserving the original PasarGuard settings template.
configure_env(){
  local db_url=""
  case "$DATABASE_KIND" in
    sqlite)
      db_url="sqlite+aiosqlite:////var/lib/pasarguard/db.sqlite3"
      ;;
    postgresql|timescaledb)
      db_url="postgresql+asyncpg://${DB_USER}:${DB_PASSWORD}@127.0.0.1:6432/${DB_NAME}"
      ;;
    mysql|mariadb)
      db_url="mysql+asyncmy://${DB_USER}:${DB_PASSWORD}@127.0.0.1:3306/${DB_NAME}"
      ;;
  esac
  sed -i -E '/^[[:space:]]*#?[[:space:]]*SQLALCHEMY_DATABASE_URL[[:space:]]*=/d; /^[[:space:]]*(DB_NAME|DB_USER|DB_PASSWORD|MYSQL_ROOT_PASSWORD|MYSQL_BUFFER_POOL_SIZE|PGADMIN_EMAIL|PGADMIN_PASSWORD|DEBUG|DOCS)[[:space:]]*=/d' "$ENV_FILE"
  sed -i -E "s/^[[:space:]]*UVICORN_HOST[[:space:]]*=.*/UVICORN_HOST = \"${PANEL_BIND}\"/" "$ENV_FILE"
  sed -i -E "s/^[[:space:]]*UVICORN_PORT[[:space:]]*=.*/UVICORN_PORT = ${PANEL_PORT}/" "$ENV_FILE"
  if [[ -n "$SUBSCRIPTION_PORT" ]]; then
    sed -i -E '/^[[:space:]]*#?[[:space:]]*IDONTPANEL_SUBSCRIPTION_PORT[[:space:]]*=/d' "$ENV_FILE"
    printf '\nIDONTPANEL_SUBSCRIPTION_PORT = "%s"\n' "$SUBSCRIPTION_PORT" >> "$ENV_FILE"
  fi
  local existing_encryption_key encryption_key
  existing_encryption_key="$(sed -nE 's/^[[:space:]]*PASARGUARD_ENCRYPTION_KEY[[:space:]]*=[[:space:]]*"?([^"[:space:]]+)"?.*$/\1/p' "$ENV_FILE" | tail -n1)"
  if [[ -n "$existing_encryption_key" && ! "$existing_encryption_key" =~ ^[A-Za-z0-9_-]{43}=$ ]]; then
    fail "Existing PASARGUARD_ENCRYPTION_KEY is invalid. Restore the original key or back up/decrypt the database before rotating it."
  fi
  if [[ -z "$existing_encryption_key" ]]; then
    encryption_key="$(openssl rand -base64 32 | tr '+/' '-_')"
    [[ "$encryption_key" =~ ^[A-Za-z0-9_-]{43}=$ ]] || fail "Could not generate a valid Panel encryption key."
    sed -i -E '/^[[:space:]]*PASARGUARD_ENCRYPTION_KEY[[:space:]]*=/d' "$ENV_FILE"
    printf '\n# Persistent key used to encrypt Node credentials and WARP profiles\nPASARGUARD_ENCRYPTION_KEY = "%s"\n' "$encryption_key" >> "$ENV_FILE"
  fi
  if [[ -n "${IDONTPANEL_IMAGE:-}" ]]; then
    sed -i -E '/^[[:space:]]*IDONTPANEL_IMAGE[[:space:]]*=/d' "$ENV_FILE"
    printf '\nIDONTPANEL_IMAGE = "%s"\n' "$IDONTPANEL_IMAGE" >> "$ENV_FILE"
  fi
  cat >> "$ENV_FILE" <<ENV

# IDONT PANEL installer-managed database configuration
SQLALCHEMY_DATABASE_URL = "${db_url}"
DEBUG = False
DOCS = False
ENV
  if [[ "$DATABASE_KIND" != sqlite ]]; then
    cat >> "$ENV_FILE" <<ENV
DB_NAME="${DB_NAME}"
DB_USER="${DB_USER}"
DB_PASSWORD="${DB_PASSWORD}"
ENV
  fi
  if [[ "$DATABASE_KIND" == mysql || "$DATABASE_KIND" == mariadb ]]; then
    cat >> "$ENV_FILE" <<ENV
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD}"
MYSQL_BUFFER_POOL_SIZE="${MYSQL_BUFFER_POOL_SIZE}"
ENV
  elif [[ "$DATABASE_KIND" == postgresql || "$DATABASE_KIND" == timescaledb ]]; then
    cat >> "$ENV_FILE" <<ENV
PGADMIN_EMAIL="pg@idontpanel.local"
PGADMIN_PASSWORD="${PGADMIN_PASSWORD}"
ENV
  fi
  if [[ "$SSL_MODE" != preserve ]]; then
    sed -i -E '/^[[:space:]]*#?[[:space:]]*UVICORN_SSL_(CERTFILE|KEYFILE|CA_TYPE)[[:space:]]*=/d' "$ENV_FILE"
  fi
  if [[ "$SSL_MODE" == domain || "$SSL_MODE" == ip || "$SSL_MODE" == custom ]]; then
    [[ -n "$SSL_CERT_CONTAINER_PATH" && -n "$SSL_KEY_CONTAINER_PATH" ]] || fail "SSL certificate paths were not set by the selected SSL mode."
    cat >> "$ENV_FILE" <<ENV
UVICORN_SSL_CERTFILE = "$SSL_CERT_CONTAINER_PATH"
UVICORN_SSL_KEYFILE = "$SSL_KEY_CONTAINER_PATH"
UVICORN_SSL_CA_TYPE = "${SSL_CA_TYPE:-public}"
ENV
  fi
  chmod 0600 "$ENV_FILE"
}

install_cert_reload_helper(){
  # acme.sh may invoke the reload command immediately during first issuance,
  # before this installer has generated docker-compose.yml or started Panel.
  # The helper treats that initial state as a successful no-op. On renewals,
  # it validates the Compose service and restarts the existing Panel container.
  local helper="/usr/local/sbin/idontpanel-cert-reload"
  install -d -m 0755 /usr/local/sbin
  {
    printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nAPP_DIR=%q\nAPP_NAME=%q\n' "$APP_DIR" "$APP_NAME"
    cat <<'RELOAD'
COMPOSE_FILE="$APP_DIR/docker-compose.yml"
if [[ ! -f "$COMPOSE_FILE" ]]; then
  echo "IDONT PANEL Panel is not deployed yet; certificate will be used at first startup."
  exit 0
fi
services="$(docker compose -f "$COMPOSE_FILE" -p "$APP_NAME" config --services)"
if ! grep -Fxq 'pasarguard' <<<"$services"; then
  echo "IDONT PANEL Compose file does not define the expected 'pasarguard' service." >&2
  exit 1
fi
container_id="$(docker compose -f "$COMPOSE_FILE" -p "$APP_NAME" ps -q pasarguard)"
if [[ -z "$container_id" ]]; then
  echo "IDONT PANEL Panel container has not been created yet; certificate will be used at first startup."
  exit 0
fi
docker compose -f "$COMPOSE_FILE" -p "$APP_NAME" restart pasarguard
RELOAD
  } > "$helper"
  chmod 0755 "$helper"
}

setup_ssl(){
  install -d -m 0750 "$DATA_DIR/certs"
  case "$SSL_MODE" in
    preserve)
      PANEL_BIND=0.0.0.0
      log "Preserving the existing Panel TLS certificate configuration and setting the listener to 0.0.0.0."
      ;;
    local)
      PANEL_BIND=0.0.0.0
      warn "TLS is disabled. Panel listens on 0.0.0.0; use a firewall and do not expose credentials over untrusted networks."
      ;;
    custom)
      PANEL_BIND=0.0.0.0
      CERT_DIR="$DATA_DIR/certs/custom"
      install -d -m 0750 "$CERT_DIR"
      install -m 0644 "$CUSTOM_CERT" "$CERT_DIR/fullchain.pem"
      install -m 0600 "$CUSTOM_KEY" "$CERT_DIR/privkey.pem"
      SSL_CERT_CONTAINER_PATH="/var/lib/pasarguard/certs/custom/fullchain.pem"
      SSL_KEY_CONTAINER_PATH="/var/lib/pasarguard/certs/custom/privkey.pem"
      SSL_CA_TYPE="${CUSTOM_CA_TYPE:-public}"
      ;;
    domain|ip)
      PANEL_BIND=0.0.0.0
      if ! command -v acme.sh >/dev/null 2>&1 && [[ ! -x /root/.acme.sh/acme.sh ]]; then
        log "Installing acme.sh for Let's Encrypt certificate management..."
        curl -fsSL https://get.acme.sh | sh
      fi
      ACME_BIN="$(command -v acme.sh || printf /root/.acme.sh/acme.sh)"
      [[ -x "$ACME_BIN" ]] || fail "acme.sh installation failed"
      "$ACME_BIN" --set-default-ca --server letsencrypt >/dev/null
      if [[ "$SSL_MODE" == domain ]]; then
        CERT_IDENTIFIER="$SSL_DOMAIN"
        CERT_DIR="$DATA_DIR/certs/$SSL_DOMAIN"
        SSL_CERT_CONTAINER_PATH="/var/lib/pasarguard/certs/$SSL_DOMAIN/fullchain.pem"
        SSL_KEY_CONTAINER_PATH="/var/lib/pasarguard/certs/$SSL_DOMAIN/privkey.pem"
        run_acme_issue_or_reuse "$ACME_BIN" --issue -d "$SSL_DOMAIN" --standalone --httpport "$SSL_HTTP_PORT"
      else
        CERT_IDENTIFIER="$SSL_IP"
        CERT_DIR="$DATA_DIR/certs/ip"
        SSL_CERT_CONTAINER_PATH="/var/lib/pasarguard/certs/ip/fullchain.pem"
        SSL_KEY_CONTAINER_PATH="/var/lib/pasarguard/certs/ip/privkey.pem"
        IP_ARGS=(-d "$SSL_IP")
        [[ -z "$SSL_IPV6" ]] || IP_ARGS+=(-d "$SSL_IPV6")
        run_acme_issue_or_reuse "$ACME_BIN" --issue "${IP_ARGS[@]}" --standalone --server letsencrypt --certificate-profile shortlived --days 6 --httpport "$SSL_HTTP_PORT"
      fi
      install -d -m 0750 "$CERT_DIR"
      install_cert_reload_helper
      "$ACME_BIN" --install-cert -d "$CERT_IDENTIFIER" \
        --key-file "$CERT_DIR/privkey.pem" \
        --fullchain-file "$CERT_DIR/fullchain.pem" \
        --reloadcmd "/usr/local/sbin/idontpanel-cert-reload"
      chmod 0600 "$CERT_DIR/privkey.pem"
      chmod 0644 "$CERT_DIR/fullchain.pem"
      command -v openssl >/dev/null 2>&1 || fail "OpenSSL is required to validate the installed TLS certificate"
      [[ -s "$CERT_DIR/privkey.pem" && -s "$CERT_DIR/fullchain.pem" ]] || fail "ACME did not install both certificate files into $CERT_DIR"
      openssl x509 -in "$CERT_DIR/fullchain.pem" -noout >/dev/null 2>&1 || fail "Installed TLS fullchain is not a valid PEM certificate"
      openssl pkey -in "$CERT_DIR/privkey.pem" -noout >/dev/null 2>&1 || fail "Installed TLS private key is not valid PEM"
      CERT_PUBKEY="$(openssl x509 -in "$CERT_DIR/fullchain.pem" -pubkey -noout | openssl pkey -pubin -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
      KEY_PUBKEY="$(openssl pkey -in "$CERT_DIR/privkey.pem" -pubout -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
      [[ -n "$CERT_PUBKEY" && "$CERT_PUBKEY" == "$KEY_PUBKEY" ]] || fail "Installed TLS certificate and private key do not match"
      SSL_CA_TYPE="public"
      log "TLS certificate is installed and validated at $CERT_DIR/"
      ;;
    *) fail "Unknown SSL mode" ;;
  esac
}

# Every deployment mode exposes the configured Panel port on all interfaces.
# TLS choice controls the URL/scheme, never the bind address.
PANEL_BIND=0.0.0.0

setup_ssl
configure_env
if [[ "$LEGACY_INSTALL" == true ]]; then
  if [[ -n "$LEGACY_TEMPLATES_CONTAINER_PATH" ]]; then
    sed -i -E '/^[[:space:]]*#?[[:space:]]*CUSTOM_TEMPLATES_DIRECTORY[[:space:]]*=/d' "$ENV_FILE"
    printf '\n# Preserved from the legacy Release installation\nCUSTOM_TEMPLATES_DIRECTORY = "%s/"\n' "${LEGACY_TEMPLATES_CONTAINER_PATH%/}" >> "$ENV_FILE"
  fi
  if [[ -n "$LEGACY_LOG_LEVEL" ]]; then
    sed -i -E '/^[[:space:]]*#?[[:space:]]*LOG_LEVEL[[:space:]]*=/d' "$ENV_FILE"
    printf 'LOG_LEVEL = "%s"\n' "$LEGACY_LOG_LEVEL" >> "$ENV_FILE"
  fi
  chmod 0600 "$ENV_FILE"
fi
write_compose

# Keep a canonical, complete source tree under APP_DIR/source because the
# generated Compose file builds from ./source and update.sh validates this path.
# The legacy APP_DIR root copy below is retained for CLI/runtime compatibility,
# but must never be treated as the Compose build context.
install -d -m 0755 "$APP_DIR/source"
rsync -a --delete \
  --exclude='.env' --exclude='docker-compose.yml' --exclude='.git' \
  --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.venv' \
  "$SOURCE_DIR/" "$APP_DIR/source/"

# Copy the Panel runtime/CLI files into the legacy root while preserving the
# canonical source tree above. Node remains fully separate.
rsync -a --delete \
\
  --exclude='.env' --exclude='docker-compose.yml' --exclude='.git' \
  --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.venv' \
  --exclude='source' \
  "$SOURCE_DIR/" "$APP_DIR/"
# Restore installer-generated deployment files after source sync.
chmod 0600 "$ENV_FILE"

step "Building the Panel image"
log "Preparing the IDONT PANEL Panel image..."
cd "$APP_DIR"
$COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" config >/dev/null || fail "Docker Compose configuration validation failed"
if [[ "${IDONTPANEL_FORCE_LOCAL_BUILD:-0}" != "1" && "$PANEL_IMAGE_CONFIGURED" == true ]] && \
   $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" pull pasarguard; then
  log "Pulled the configured IDONT PANEL image $PANEL_IMAGE."
else
  if [[ "${IDONTPANEL_FORCE_LOCAL_BUILD:-0}" == "1" ]]; then
    log "Forced local build from the exact Panel source bundle (configured/stale image pull is disabled)."
  elif [[ "$PANEL_IMAGE_CONFIGURED" == true ]]; then
    warn "Configured prebuilt image could not be pulled; building the bundled source as a safe fallback."
  else
    log "Building the bundled IDONT PANEL source with BuildKit layer and package caches."
  fi
  # Always ask BuildKit to resolve the current source. Docker reuses unchanged
  # layers, but an existing image tag must never suppress a source update.
  DOCKER_BUILDKIT=1 COMPOSE_DOCKER_CLI_BUILD=1 \
    $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" build --progress=auto pasarguard
fi
$COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" up -d --no-build --remove-orphans

# Prove the exact application credentials through PgBouncer before reporting
# a healthy database deployment. A running PgBouncer process alone does not
# prove that its auth file accepts the Panel's DB_USER/DB_PASSWORD pair.
verify_pgbouncer_auth(){
  case "$DATABASE_KIND" in
    postgresql|timescaledb) ;;
    *) return 0 ;;
  esac
  local db_service="postgresql"
  [[ "$DATABASE_KIND" != timescaledb ]] || db_service="timescaledb"
  local attempt
  for attempt in $(seq 1 12); do
    if $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" exec -T \
      -e "PGPASSWORD=$DB_PASSWORD" "$db_service" \
      psql -h pgbouncer -p 6432 -U "$DB_USER" -d "$DB_NAME" \
      -Atqc 'SELECT 1' >/dev/null 2>&1; then
      log "PgBouncer authenticated the configured database user successfully."
      return 0
    fi
    sleep 3
  done
  $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" stop pasarguard >/dev/null 2>&1 || true
  fail "PgBouncer is running but rejected the configured DB_USER/DB_PASSWORD credentials. Panel was stopped; database files were not removed. Check the target database role and PgBouncer auth configuration."
}
verify_pgbouncer_auth

step "Starting services and verifying health"
log "Waiting for database and Panel health checks..."
HEALTHY=false
PANEL_CONTAINER=""
NO_CONTAINER_COUNT=0
for _ in $(seq 1 180); do
  PANEL_CONTAINER="$($COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" ps -q pasarguard 2>/dev/null || true)"
  if [[ -z "$PANEL_CONTAINER" ]]; then
    NO_CONTAINER_COUNT=$((NO_CONTAINER_COUNT + 1))
    if [[ "$NO_CONTAINER_COUNT" -ge 15 ]]; then
      warn "Panel container was not created after 30 seconds; stopping health wait early."
      break
    fi
  else
    NO_CONTAINER_COUNT=0
    CONTAINER_STATE="$(docker inspect -f '{{.State.Status}}' "$PANEL_CONTAINER" 2>/dev/null || true)"
    RESTART_COUNT="$(docker inspect -f '{{.RestartCount}}' "$PANEL_CONTAINER" 2>/dev/null || echo 0)"
    if [[ "$CONTAINER_STATE" == exited || "$CONTAINER_STATE" == dead ]] || [[ "$RESTART_COUNT" =~ ^[0-9]+$ && "$RESTART_COUNT" -ge 3 ]]; then
      warn "Panel container is failing (state=$CONTAINER_STATE, restarts=$RESTART_COUNT); stopping health wait early."
      break
    fi
    CONTAINER_HEALTH="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$PANEL_CONTAINER" 2>/dev/null || true)"
    if [[ "$CONTAINER_HEALTH" == healthy ]]; then
      if [[ "$SSL_MODE" == domain || "$SSL_MODE" == ip || "$SSL_MODE" == custom || "$SSL_MODE" == preserve ]]; then
        curl -kfsS "https://127.0.0.1:${PANEL_PORT}/health" >/dev/null 2>&1 && HEALTHY=true
      else
        curl -fsS "http://127.0.0.1:${PANEL_PORT}/health" >/dev/null 2>&1 && HEALTHY=true
      fi
    fi
  fi
  [[ "$HEALTHY" == true ]] && break
  sleep 2
done
if [[ "$HEALTHY" != true ]]; then
  $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" ps >&2 || true
  $COMPOSE -f "$COMPOSE_FILE" -p "$APP_NAME" logs --tail=120 >&2 || true
  fail "Panel did not become healthy. Review the logs above; no success is reported."
fi

# Install a namespaced management CLI. Provide the original `pasarguard` alias
# only when it does not already belong to another installation.
install -d -m 0755 "${BIN_DIR}"
{
  printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nAPP_DIR=%q\n' "$APP_DIR"
  cat <<'CLI'
COMPOSE_FILE="$APP_DIR/docker-compose.yml"
APP_NAME="idontpanel"
cd "$APP_DIR"
COMPOSE=(docker compose -f "$COMPOSE_FILE" -p "$APP_NAME")
usage(){
  cat <<'HELP'
IDONT PANEL management CLI
  idontpanel cli <args...>       Run the IDONT PANEL in-container CLI
  idont cli <args...>            Short alias for the IDONT PANEL CLI
  idontpanel tui                 Open the IDONT PANEL TUI
  idontpanel status              Show Compose service status
  idontpanel logs [-f]           Show Panel/Database logs
  idontpanel up|down|restart     Manage the Panel stack
HELP
}
cmd="${1:-help}"; [[ $# -gt 0 ]] && shift || true
case "$cmd" in
  cli)
    exec "${COMPOSE[@]}" exec -T -e CLI_PROG_NAME="idontpanel cli" pasarguard pasarguard-cli "$@"
    ;;
  tui)
    exec "${COMPOSE[@]}" exec -it -e TUI_PROG_NAME="idontpanel tui" pasarguard pasarguard-tui "$@"
    ;;
  status) exec "${COMPOSE[@]}" ps ;;
  logs) exec "${COMPOSE[@]}" logs "$@" ;;
  up) exec "${COMPOSE[@]}" up -d --remove-orphans ;;
  down) exec "${COMPOSE[@]}" down ;;
  restart) exec "${COMPOSE[@]}" restart ;;
  version) cat "$APP_DIR/IDONT_PANEL_VERSION" 2>/dev/null || echo 'IDONT PANEL 6.7.12-dev' ;;
  help|--help|-h) usage ;;
  *) echo "Unknown command: $cmd" >&2; usage >&2; exit 2 ;;
esac
CLI
} > "${BIN_DIR}/idontpanel"
chmod 0755 "${BIN_DIR}/idontpanel"
ln -sfn "${BIN_DIR}/idontpanel" "${BIN_DIR}/idont"
# Preserve legacy command names without overwriting an unrelated existing executable.

if [[ ! -e "${BIN_DIR}/pasarguard" ]]; then ln -s "${BIN_DIR}/idontpanel" "${BIN_DIR}/pasarguard"; fi
log "Installed CLI: idontpanel cli generate-temp-key (alias: idont cli --help)"

if [[ -n "$SUBSCRIPTION_PORT" ]] && command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -qi '^Status: active'; then
  ufw allow "${SUBSCRIPTION_PORT}/tcp" comment 'IDONT PANEL secondary Panel listener' >/dev/null || warn "Could not open secondary port ${SUBSCRIPTION_PORT}/tcp in UFW; configure the firewall manually."
fi
log "Panel installation completed successfully."
if [[ "$LEGACY_INSTALL" == true ]]; then
  echo "Legacy backup:      $LEGACY_ARCHIVE"
  echo "Legacy quarantine:  $LEGACY_QUARANTINE"
  echo "Legacy templates/data preserved at: $DATA_DIR"
fi
if [[ "$SSL_MODE" == local ]]; then
  echo "Dashboard: http://SERVER_IP:${PANEL_PORT}/dashboard/ (listening on 0.0.0.0; HTTP only)"
elif [[ "$SSL_MODE" == domain ]]; then
  echo "Dashboard: https://${SSL_DOMAIN}:${PANEL_PORT}/dashboard/"
elif [[ "$SSL_MODE" == ip ]]; then
  echo "Dashboard: https://${SSL_IP}:${PANEL_PORT}/dashboard/"
elif [[ "$SSL_MODE" == custom || "$SSL_MODE" == preserve ]]; then
  echo "Dashboard: https://SERVER_IP:${PANEL_PORT}/dashboard/"
else
  echo "Dashboard: https://SERVER_IP:${PANEL_PORT}/dashboard/"
fi
cat <<'OWNER'

Create the first Owner account using the IDONT PANEL CLI:
  sudo idontpanel cli generate-temp-key
Then open the dashboard login page -> Owner access -> Create owner, and use
that one-time key to set the Owner username and password. The key expires
within five minutes and can be used only once.

If the original `pasarguard` command already existed on this server, use:
  sudo idontpanel cli generate-temp-key
OWNER
