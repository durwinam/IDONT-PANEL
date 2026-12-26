"""Resolve the panel's own TLS certificate/key paths straight from its .env file."""
import os
from pathlib import Path

from dotenv import dotenv_values

CERT_KEY = "UVICORN_SSL_CERTFILE"
KEY_KEY = "UVICORN_SSL_KEYFILE"


def _env_candidates() -> list[Path]:
    seen: list[Path] = []
    explicit = os.environ.get("IDONT_ENV_FILE") or os.environ.get("PANEL_ENV_FILE")
    raw = [explicit, ".env", "/code/.env", "/opt/idontpanel/.env", "/opt/pasarguardpro/.env", "/opt/pasarguard/.env"]
    for item in raw:
        if not item:
            continue
        path = Path(item).expanduser()
        if path not in seen:
            seen.append(path)
    return seen


def read_panel_ssl_paths(fallback_cert: str | None = None, fallback_key: str | None = None) -> tuple[str | None, str | None]:
    """Return (certificate_file, key_file) re-read from the panel .env on every call.

    The .env is read fresh so a certificate changed after startup is honoured.
    Relative paths are resolved against the directory of the .env they came from.
    Falls back to process environment, then to the startup settings.
    """
    for env_path in _env_candidates():
        try:
            if not env_path.is_file():
                continue
            values = dotenv_values(env_path)
        except OSError:
            continue
        cert = (values.get(CERT_KEY) or "").strip()
        key = (values.get(KEY_KEY) or "").strip()
        if cert and key:
            base = env_path.resolve().parent
            cert_path = Path(cert).expanduser()
            key_path = Path(key).expanduser()
            if not cert_path.is_absolute():
                cert_path = base / cert_path
            if not key_path.is_absolute():
                key_path = base / key_path
            return os.path.abspath(cert_path), os.path.abspath(key_path)
    cert = (os.environ.get(CERT_KEY) or fallback_cert or "").strip()
    key = (os.environ.get(KEY_KEY) or fallback_key or "").strip()
    return (cert or None), (key or None)
