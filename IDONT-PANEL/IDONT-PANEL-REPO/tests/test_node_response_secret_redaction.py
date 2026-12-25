from app.db.models import DataLimitResetStrategy, NodeConnectionType, NodeStatus
from app.models.node import NodeDetailsResponse, NodeResponse


CERT = """-----BEGIN CERTIFICATE-----
MIIBvTCCAWOgAwIBAgIRAIY9Lzn0T3VFedUnT9idYkEwCgYIKoZIzj0EAwIwJjER
MA8GA1UEChMIWHJheSBJbmMxETAPBgNVBAMTCFhyYXkgSW5jMB4XDTIzMDUyMTA4
NDUxMVoXDTMzMDMyOTA5NDUxMVowJjERMA8GA1UEChMIWHJheSBJbmMxETAPBgNV
BAMTCFhyYXkgSW5jMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEGAmB8CILK7Q1
FG47g5VXg/oX3EFQqlW8B0aZAftYpHGLm4hEYVA4MasoGSxRuborhGu3lDvlt0cZ
aQTLvO/IK6NyMHAwDgYDVR0PAQH/BAQDAgWgMBMGA1UdJQQMMAoGCCsGAQUFBwMB
MAwGA1UdEwEB/wQCMAAwOwYDVR0RBDQwMoILZ3N0YXRpYy5jb22CDSouZ3N0YXRp
Yy5jb22CFCoubWV0cmljLmdzdGF0aWMuY29tMAoGCCqGSM49BAMCA0gAMEUCIQC1
XMIz1XwJrcu3BSZQFlNteutyepHrIttrtsfdd05YsQIgAtCg53wGUSSOYGL8921d
KuUcpBWSPkvH6y3Ak+YsTMg=
-----END CERTIFICATE-----"""


def test_node_response_never_serializes_management_api_key():
    response = NodeResponse(
        id=1, name="node", address="node.example.com", port=62050, api_port=62051,
        usage_coefficient=1, connection_type=NodeConnectionType.grpc, server_ca=CERT,
        keep_alive=60, core_config_id=1, api_key="123e4567-e89b-12d3-a456-426614174000",
        data_limit=0, data_limit_reset_strategy=DataLimitResetStrategy.no_reset, reset_time=-1,
        default_timeout=10, internal_timeout=15, xray_version=None, node_version="0.6.2-dev",
        status=NodeStatus.connected, message=None,
        proxy_url="socks5://127.0.0.1:1080",
    )
    payload = response.model_dump()
    assert "api_key" not in payload
    assert "proxy_url" not in payload
    assert payload["has_api_key"] is True
    assert payload["has_proxy_url"] is True

    details = NodeDetailsResponse.model_validate(response)
    detail_payload = details.model_dump()
    assert detail_payload["api_key"] == "123e4567-e89b-12d3-a456-426614174000"
    assert detail_payload["proxy_url"] == "socks5://127.0.0.1:1080"
