#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/acme-issue-guard.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/acme-skip" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' '[Tue Dec  8 03:04:47 AM UTC 2026] Domains not changed.'
printf '%s\n' '[Tue Dec  8 03:04:47 AM UTC 2026] Skipping. Next renewal time is: 2027-02-05T06:50:37Z'
exit 2
MOCK
cat > "$TMP/acme-fail" <<'MOCK'
#!/usr/bin/env bash
echo 'Invalid response from ACME server' >&2
exit 1
MOCK
cat > "$TMP/acme-ok" <<'MOCK'
#!/usr/bin/env bash
echo 'Certificate issued successfully'
exit 0
MOCK
chmod +x "$TMP"/acme-*

run_acme_issue_or_reuse "$TMP/acme-ok" --issue | grep -q 'issued successfully'
run_acme_issue_or_reuse "$TMP/acme-skip" --issue | grep -q 'continuing to install/reuse'
if run_acme_issue_or_reuse "$TMP/acme-fail" --issue >/dev/null 2>&1; then
  echo 'A real ACME error must remain fatal' >&2
  exit 1
fi

grep -Fq 'run_acme_issue_or_reuse "$ACME_BIN" --issue' "$ROOT/install-pro-safe.sh"
grep -Fq 'openssl x509 -in "$CERT_DIR/fullchain.pem" -noout' "$ROOT/install-pro-safe.sh"
grep -Fq 'UVICORN_SSL_CERTFILE = "$SSL_CERT_CONTAINER_PATH"' "$ROOT/install-pro-safe.sh"
grep -Fq 'UVICORN_SSL_KEYFILE = "$SSL_KEY_CONTAINER_PATH"' "$ROOT/install-pro-safe.sh"
grep -Fq '/var/lib/idontpanel:/var/lib/pasarguard' "$ROOT/docker-compose.yml"
echo 'ACME skip/reuse, fatal-error, certificate validation, and Panel path tests passed.'
