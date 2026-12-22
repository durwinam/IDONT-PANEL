import pytest
from pydantic import ValidationError

from app.db.models import CoreType
from app.models.core import CoreCreate


def payload(core_type):
    return {
        "name": "test-core",
        "config": {"inbounds": [], "outbounds": []},
        "type": core_type,
        "exclude_inbound_tags": [],
        "fallbacks_inbound_tags": [],
    }


@pytest.mark.parametrize("core_type", [CoreType.xray, CoreType.wg, None])
def test_core_create_accepts_implemented_backends(core_type):
    model = CoreCreate.model_validate(payload(core_type))
    assert model.type == core_type


@pytest.mark.parametrize("core_type", [CoreType.mtproto, CoreType.singbox])
def test_core_create_rejects_reserved_backends(core_type):
    with pytest.raises(ValidationError, match="not implemented by the current Node runtime"):
        CoreCreate.model_validate(payload(core_type))
