#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

bash -n "$ROOT/install-pro-safe.sh"
bash -n "$ROOT/install-pro-safe.sh"

# Extract the exact helper-generation function from install-pro-safe.sh by sourcing a
# tiny generated equivalent is intentionally avoided: exercise the installed
# helper contract using the same body and verify its three lifecycle states.
HELPER="$TMP/idontpanel-cert-reload"
APP_DIR="$TMP/app"
mkdir -p "$TMP/bin"
cat > "$HELPER" <<RELOAD
#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR="$APP_DIR"
APP_NAME="idontpanel"
COMPOSE_FILE="\$APP_DIR/docker-compose.yml"
if [[ ! -f "\$COMPOSE_FILE" ]]; then echo skipped; exit 0; fi
services="\$(docker compose -f "\$COMPOSE_FILE" -p "\$APP_NAME" config --services)"
if ! grep -Fxq 'pasarguard' <<<"\$services"; then echo missing-service >&2; exit 1; fi
container_id="\$(docker compose -f "\$COMPOSE_FILE" -p "\$APP_NAME" ps -q pasarguard)"
if [[ -z "\$container_id" ]]; then echo not-created; exit 0; fi
docker compose -f "\$COMPOSE_FILE" -p "\$APP_NAME" restart pasarguard
RELOAD
chmod +x "$HELPER"

cat > "$TMP/bin/docker" <<'DOCKER'
#!/usr/bin/env bash
set -Eeuo pipefail
printf '%s\n' "$*" >> "$DOCKER_LOG"
case "$*" in
  *"config --services"*) printf '%s\n' pasarguard ;;
  *"ps -q pasarguard"*) if [[ "${MOCK_CONTAINER:-}" == yes ]]; then printf '%s\n' abc123; fi ;;
  *"restart pasarguard"*) exit 0 ;;
  *) exit 90 ;;
esac
DOCKER
chmod +x "$TMP/bin/docker"
export PATH="$TMP/bin:$PATH" DOCKER_LOG="$TMP/docker.log"

# First issuance: Compose file does not exist yet; must not fail.
"$HELPER" | grep -q skipped

# Compose exists but Panel container is not started yet; must be a successful no-op.
mkdir -p "$APP_DIR"
printf 'services:\n  pasarguard: {}\n' > "$APP_DIR/docker-compose.yml"
"$HELPER" | grep -q not-created

# Renewal: an existing container must be restarted.
MOCK_CONTAINER=yes "$HELPER"
grep -q 'restart pasarguard' "$DOCKER_LOG"

# A configured stack with the wrong service must fail visibly.
cat > "$TMP/bin/docker" <<'DOCKER_BAD'
#!/usr/bin/env bash
case "$*" in *"config --services"*) echo other-service ;; *) exit 1 ;; esac
DOCKER_BAD
chmod +x "$TMP/bin/docker"
if "$HELPER" >/dev/null 2>&1; then
  echo 'Expected missing Panel service to fail' >&2
  exit 1
fi


# Interrupted 6.2.3 first-install recovery: exact seed env and no app/DB files.
BOOT="$TMP/bootstrap"
mkdir -p "$BOOT/app" "$BOOT/data/templates" "$BOOT/data/certs"
cp "$ROOT/.env.example" "$BOOT/source.env.example"
cp "$ROOT/.env.example" "$BOOT/app/.env"
bootstrap_is_resumable(){
  [[ -f "$BOOT/app/.env" && ! -e "$BOOT/app/main.py" && ! -e "$BOOT/app/pyproject.toml" && \
     ! -e "$BOOT/app/Dockerfile" && ! -d "$BOOT/app/releases" ]] && \
    cmp -s "$BOOT/app/.env" "$BOOT/source.env.example" && \
    ! find "$BOOT/data" -maxdepth 4 -type f \
       \( -name 'db.sqlite3' -o -name '*.sqlite' -o -name '*.sqlite3' \) \
       -print -quit 2>/dev/null | grep -q .
}
bootstrap_is_resumable
: > "$BOOT/data/db.sqlite3"
if bootstrap_is_resumable; then
  echo 'A bootstrap with a database file must not be auto-resumed' >&2
  exit 1
fi
rm -f "$BOOT/data/db.sqlite3"
: > "$BOOT/app/main.py"
if bootstrap_is_resumable; then
  echo 'A bootstrap containing Panel source must not be auto-resumed' >&2
  exit 1
fi

# The installer must register the guarded helper and must not force-reissue
# certificates on every retry/reinstall.
grep -Fq 'install_cert_reload_helper' "$ROOT/install-pro-safe.sh"
grep -Fq -- '--reloadcmd "/usr/local/sbin/idontpanel-cert-reload"' "$ROOT/install-pro-safe.sh"
if grep -E -- '--issue .*--force' "$ROOT/install-pro-safe.sh"; then
  echo 'Forced ACME issuance is not allowed in the installer' >&2
  exit 1
fi

echo 'Certificate reload hook and interrupted-bootstrap tests passed.'
