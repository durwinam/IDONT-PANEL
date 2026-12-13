#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

command -v uv >/dev/null 2>&1 || {
  echo "uv is required to refresh the locked security dependencies." >&2
  exit 1
}

python_version="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)"
if [[ "$python_version" != "3.14" ]]; then
  echo "This project requires Python 3.14; found ${python_version:-unknown}." >&2
  exit 1
fi

uv lock --upgrade-package fastapi --upgrade-package pyjwt
uv sync --frozen --no-dev

uv run python - <<'PY'
import fastapi, jwt
assert fastapi.__version__ == "0.163.2", fastapi.__version__
assert jwt.__version__ == "2.15.1", jwt.__version__
print(f"Security dependency check passed: FastAPI {fastapi.__version__}, PyJWT {jwt.__version__}")
PY
