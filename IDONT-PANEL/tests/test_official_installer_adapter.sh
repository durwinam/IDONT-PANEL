#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

bash -n "$ROOT/install.sh"
bash -n "$ROOT/install-pro-safe.sh"

python3 - "$ROOT/install.sh" "$TMP/adapter.py" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
a=s.index('python3 - "$TMP_DIR/pasarguard.sh" <<\'PY\'\n') + len('python3 - "$TMP_DIR/pasarguard.sh" <<\'PY\'\n')
b=s.index('\nPY\n', a)
Path(sys.argv[2]).write_text(s[a:b] + '\n')
PY
python3 -m py_compile "$TMP/adapter.py"
cp "$ROOT/tests/fixtures/official-installer-adapter.fixture.sh" "$TMP/upstream.sh"
python3 "$TMP/adapter.py" "$TMP/upstream.sh"
bash -n "$TMP/upstream.sh"

grep -Fq 'local target_image="${IDONTPANEL_IMAGE}"' "$TMP/upstream.sh"
grep -Fq 'strenv(APP_DIR) + "/source"' "$TMP/upstream.sh"
grep -Fq '"/code/healthcheck.sh"' "$TMP/upstream.sh"
grep -Fq 'PASARGUARD_ENCRYPTION_KEY' "$TMP/upstream.sh"
grep -Fq 'run_acme_issue_or_reuse "$acme_bin" --issue' "$TMP/upstream.sh"
grep -Fq 'grep -Fxq "$prefixed_vol"' "$TMP/upstream.sh"
grep -Fq 'idontpanel cli' "$TMP/upstream.sh"
if grep -Fq 'if ! "$acme_bin" --issue' "$TMP/upstream.sh"; then
  echo 'The adapter must replace forced ACME issuance with the Pro guard.' >&2
  exit 1
fi

echo 'Official installer adapter tests passed.'
