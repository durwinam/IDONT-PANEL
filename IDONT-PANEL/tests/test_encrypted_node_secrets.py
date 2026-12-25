import json

from cryptography.fernet import Fernet

from app.db import secure_types


def test_node_api_key_encryption_round_trip(monkeypatch):
    fernet = Fernet(Fernet.generate_key())
    monkeypatch.setattr(secure_types, "_get_fernet", lambda: fernet)
    plain = "123e4567-e89b-12d3-a456-426614174000"
    encrypted = secure_types.encrypt_secret_string(plain)
    assert encrypted.startswith("pgpenc:v1:")
    assert encrypted != plain
    assert secure_types.decrypt_secret_string(encrypted) == plain


def test_warp_profile_encryption_round_trip(monkeypatch):
    fernet = Fernet(Fernet.generate_key())
    monkeypatch.setattr(secure_types, "_get_fernet", lambda: fernet)
    payload = {"protocol": "wireguard", "settings": {"secretKey": "private"}}
    encrypted = secure_types.encrypt_secret_json(payload)
    assert set(encrypted) == {"__pasarguardpro_encrypted_v1__"}
    assert payload["settings"]["secretKey"] not in json.dumps(encrypted)
    assert secure_types.decrypt_secret_json(encrypted) == payload


def test_legacy_plaintext_rows_remain_readable(monkeypatch):
    monkeypatch.setattr(secure_types, "_get_fernet", lambda: None)
    assert secure_types.decrypt_secret_string("legacy-plain-key") == "legacy-plain-key"
    payload = {"protocol": "wireguard"}
    assert secure_types.decrypt_secret_json(payload) == payload


def test_plain_secret_that_looks_like_an_envelope_is_still_encrypted(monkeypatch):
    fernet = Fernet(Fernet.generate_key())
    monkeypatch.setattr(secure_types, "_get_fernet", lambda: fernet)
    plain = "pgpenc:v1:not-a-real-token"
    encrypted = secure_types.encrypt_secret_string(plain)
    assert encrypted != plain
    assert secure_types.decrypt_secret_string(encrypted) == plain


def test_warp_payload_cannot_bypass_encryption_with_reserved_marker(monkeypatch):
    fernet = Fernet(Fernet.generate_key())
    monkeypatch.setattr(secure_types, "_get_fernet", lambda: fernet)
    payload = {"__pasarguardpro_encrypted_v1__": "user-supplied-value", "protocol": "wireguard"}
    encrypted = secure_types.encrypt_secret_json(payload)
    assert set(encrypted) == {"__pasarguardpro_encrypted_v1__"}
    assert secure_types.decrypt_secret_json(encrypted) == payload
