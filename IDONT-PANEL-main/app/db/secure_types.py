"""Transparent encryption for high-value Node credentials and WARP profiles.

Legacy plaintext rows remain readable and are converted by the 6.3.0 Alembic
migration. New writes are encrypted when PASARGUARD_ENCRYPTION_KEY is set.
"""

import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.types import JSON, String, TypeDecorator

_STRING_PREFIX = "pgpenc:v1:"
_JSON_MARKER = "__pasarguardpro_encrypted_v1__"


def _get_fernet() -> Fernet | None:
    # Import lazily to avoid config/model import cycles.
    from config import runtime_settings

    key = runtime_settings.encryption_key
    if not key:
        return None
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise RuntimeError("PASARGUARD_ENCRYPTION_KEY must be a valid Fernet URL-safe base64 key") from None


def encrypt_secret_string(value: str, fernet: Fernet | None = None) -> str:
    fernet = fernet or _get_fernet()
    if fernet is None:
        from config import runtime_settings
        if runtime_settings.testing:
            return value
        raise RuntimeError("PASARGUARD_ENCRYPTION_KEY is required to encrypt stored secrets")
    return _STRING_PREFIX + fernet.encrypt(value.encode("utf-8")).decode("ascii")


def is_encrypted_secret_string(value: str | None, fernet: Fernet | None = None) -> bool:
    if not value or not value.startswith(_STRING_PREFIX):
        return False
    fernet = fernet or _get_fernet()
    if fernet is None:
        return False
    try:
        fernet.decrypt(value[len(_STRING_PREFIX):].encode("ascii"))
        return True
    except (InvalidToken, UnicodeEncodeError):
        raise RuntimeError(
            "An encrypted database secret cannot be opened with PASARGUARD_ENCRYPTION_KEY; restore the original key"
        ) from None


def decrypt_secret_string(value: str, fernet: Fernet | None = None) -> str:
    if not value.startswith(_STRING_PREFIX):
        return value
    fernet = fernet or _get_fernet()
    if fernet is None:
        raise RuntimeError("Encrypted database secrets exist but PASARGUARD_ENCRYPTION_KEY is missing")
    try:
        return fernet.decrypt(value[len(_STRING_PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError):
        raise RuntimeError(
            "Could not decrypt a stored Node API key; verify PASARGUARD_ENCRYPTION_KEY and backups"
        ) from None


def encrypt_secret_json(value: dict[str, Any], fernet: Fernet | None = None) -> dict[str, str]:
    fernet = fernet or _get_fernet()
    if fernet is None:
        from config import runtime_settings
        if runtime_settings.testing:
            return value
        raise RuntimeError("PASARGUARD_ENCRYPTION_KEY is required to encrypt stored WARP profiles")
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return {_JSON_MARKER: encrypt_secret_string(payload, fernet)}


def is_encrypted_secret_json(value: Any, fernet: Fernet | None = None) -> bool:
    if not isinstance(value, dict) or set(value) != {_JSON_MARKER}:
        return False
    token = value.get(_JSON_MARKER)
    return isinstance(token, str) and is_encrypted_secret_string(token, fernet)


def decrypt_secret_json(value: Any, fernet: Fernet | None = None) -> Any:
    if not isinstance(value, dict) or set(value) != {_JSON_MARKER}:
        return value
    fernet = fernet or _get_fernet()
    if fernet is None:
        raise RuntimeError("Encrypted WARP profiles exist but PASARGUARD_ENCRYPTION_KEY is missing")
    try:
        payload = decrypt_secret_string(value[_JSON_MARKER], fernet)
        result = json.loads(payload)
    except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        raise RuntimeError(
            "Could not decrypt a stored WARP profile; verify PASARGUARD_ENCRYPTION_KEY and backups"
        ) from None
    if not isinstance(result, dict):
        raise RuntimeError("Decrypted WARP profile has an invalid structure")
    return result


class EncryptedString(TypeDecorator[str]):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect):
        if value is None:
            return None
        return encrypt_secret_string(value)

    def process_result_value(self, value: str | None, dialect):
        if value is None:
            return None
        return decrypt_secret_string(value)


class EncryptedJSON(TypeDecorator[dict[str, Any]]):
    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: dict[str, Any] | None, dialect):
        if value is None:
            return None
        return encrypt_secret_json(value)

    def process_result_value(self, value: Any, dialect):
        return decrypt_secret_json(value)
