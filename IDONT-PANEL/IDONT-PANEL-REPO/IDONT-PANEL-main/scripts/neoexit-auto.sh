#!/usr/bin/env bash
# Install/upgrade the official NeoExit release on the IDONT PANEL host.
# NeoExit is proprietary: this script downloads and runs only its official installer;
# it does not vendor, patch, modify, or redistribute NeoExit source/binaries.
set -Eeuo pipefail

MODE="${1:-install}"
[[ "$MODE" == install || "$MODE" == update ]] || { echo "Usage: $0 [install|update]" >&2; exit 2; }
[[ "${NEOEXIT_AUTO_INSTALL:-0}" == 1 ]] || { echo "[IDONT PANEL] NeoExit auto-install is off (set NEOEXIT_AUTO_INSTALL=1 to enable)."; exit 0; }

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  echo "[IDONT PANEL] NeoExit auto-install requires root; skipped." >&2
  exit 0
fi

LOCK_DIR="/run/lock"
install -d -m 0755 "$LOCK_DIR"
exec 9>"$LOCK_DIR/idontpanel-neoexit.lock"
if ! flock -n 9; then
  echo "[IDONT PANEL] Another NeoExit install/update is already running; skipped."
  exit 0
fi

STATE_DIR="/var/lib/idontpanel"
LOG_DIR="/var/log/idont-panel/operations"
install -d -m 0750 "$STATE_DIR" "$LOG_DIR"
STATUS_FILE="$STATE_DIR/neoexit-install-status.json"
LOG_FILE="$LOG_DIR/neoexit-${MODE}-$(date -u +%Y%m%dT%H%M%SZ).log"
INSTALLER_URL="https://raw.githubusercontent.com/neoauroraproject/neoexit/main/install.sh"
TMP_DIR="$(mktemp -d /tmp/idontpanel-neoexit.XXXXXX)"
cleanup() { rm -rf -- "$TMP_DIR"; }
trap cleanup EXIT

write_status() {
  local state="$1" message="$2" tmp="$STATUS_FILE.tmp.$$"
  python3 - "$state" "$message" "$MODE" > "$tmp" <<'PY'
import datetime, json, sys
print(json.dumps({"status":sys.argv[1],"message":sys.argv[2][:500],"mode":sys.argv[3],"checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat()}, ensure_ascii=False))
PY
  chmod 0640 "$tmp"
  mv -f -- "$tmp" "$STATUS_FILE"
}

{
  echo "[IDONT PANEL] NeoExit official installer: $MODE"
  echo "[IDONT PANEL] Source: $INSTALLER_URL"
  command -v curl >/dev/null 2>&1 || { echo "curl is required"; write_status failed "curl is required"; exit 0; }
  command -v bash >/dev/null 2>&1 || { echo "bash is required"; write_status failed "bash is required"; exit 0; }
  if ! curl --fail --location --silent --show-error --retry 2 --connect-timeout 15 --max-time 120 \
      --proto '=https' --tlsv1.2 "$INSTALLER_URL" -o "$TMP_DIR/neoexit-install.sh"; then
    echo "[IDONT PANEL] Could not download the official NeoExit installer. Panel operation continues."
    write_status failed "Could not download official NeoExit installer"
    exit 0
  fi
  # Reject HTML/error pages and unexpected payloads before executing downloaded root code.
  if ! grep -q '^REPO="neoauroraproject/neoexit"' "$TMP_DIR/neoexit-install.sh" || \
     ! grep -q -- '--upgrade' "$TMP_DIR/neoexit-install.sh" || \
     ! bash -n "$TMP_DIR/neoexit-install.sh"; then
    echo "[IDONT PANEL] Downloaded installer failed identity/syntax checks."
    write_status failed "Official installer identity or syntax check failed"
    exit 0
  fi
  chmod 0700 "$TMP_DIR/neoexit-install.sh"
  echo "[IDONT PANEL] Running official NeoExit installer in non-interactive upgrade/install mode..."
  if timeout --signal=TERM --kill-after=20s 900s bash "$TMP_DIR/neoexit-install.sh" --upgrade; then
    if systemctl is-active --quiet neoexit; then
      write_status installed "Official NeoExit installer completed; neoexit.service is active"
      echo "[IDONT PANEL] NeoExit installed/updated and service is active."
    else
      write_status warning "Installer completed but neoexit.service is not active; inspect systemctl status neoexit"
      echo "[IDONT PANEL] NeoExit installer completed, but service is not active. Check systemctl status neoexit."
    fi
  else
    rc=$?
    write_status failed "Official NeoExit installer failed with exit code $rc"
    echo "[IDONT PANEL] NeoExit installation/update failed (exit $rc); IDONT PANEL install/update will continue."
  fi
} 2>&1 | tee -a "$LOG_FILE"
exit 0
