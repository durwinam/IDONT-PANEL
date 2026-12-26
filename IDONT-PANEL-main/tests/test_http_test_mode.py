from config import ServerSettings


def test_insecure_http_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("PASARGUARD_ALLOW_INSECURE_HTTP", raising=False)
    settings = ServerSettings(_env_file=None)
    assert settings.allow_insecure_http is False


def test_insecure_http_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("PASARGUARD_ALLOW_INSECURE_HTTP", "true")
    settings = ServerSettings(_env_file=None)
    assert settings.allow_insecure_http is True
