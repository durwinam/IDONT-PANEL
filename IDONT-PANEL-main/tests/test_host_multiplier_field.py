from pydantic import ValidationError
import pytest

from app.models.host import CreateHost


def _payload(**overrides):
    payload = {
        "remark": "test-host",
        "address": {"example.com"},
        "inbound_tag": "vless-in",
        "priority": 0,
    }
    payload.update(overrides)
    return payload


def test_host_multiplier_defaults_to_one():
    assert CreateHost(**_payload()).multiplier == 1.0


@pytest.mark.parametrize("value", [0, -1, 1000.1, float("inf"), float("nan")])
def test_host_multiplier_rejects_invalid_values(value):
    with pytest.raises(ValidationError):
        CreateHost(**_payload(multiplier=value))


@pytest.mark.parametrize("value", [0.25, 1.0, 1.5, 2.75, 1000])
def test_host_multiplier_accepts_positive_decimal_values(value):
    assert CreateHost(**_payload(multiplier=value)).multiplier == value
