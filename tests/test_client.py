from __future__ import annotations

import ssl
from unittest.mock import Mock

import pytest

from aliyun_api_gateway import (
    ApiGatewayClient,
    ApiGatewayConfigurationError,
    ApiGatewayHTTPError,
    ApiGatewayRequest,
    ApiGatewayResponse,
)
from aliyun_api_gateway.constants import X_CA_NONCE, X_CA_TIMESTAMP
from aliyun_api_gateway.models import SignedRequest


class RecordingTransport:
    def __init__(self) -> None:
        self.request: SignedRequest | None = None
        self.timeout: float | None = None

    def send(
        self,
        request: SignedRequest,
        *,
        timeout: float,
        ssl_context: ssl.SSLContext | None,
    ) -> ApiGatewayResponse:
        self.request = request
        self.timeout = timeout
        return ApiGatewayResponse(
            201,
            "Created",
            (("Content-Type", "application/json"),),
            b"{}",
            request.url,
        )


def test_send_uses_injected_clock_nonce_and_transport() -> None:
    transport = RecordingTransport()
    client = ApiGatewayClient(
        "https://example.com",
        "app-key",
        "app-secret",
        timeout=12.5,
        transport=transport,
        clock=lambda: 1_700_000_000.125,
        nonce_factory=lambda: "deterministic-nonce",
    )

    response = client.send(ApiGatewayRequest("GET", "/status"))

    assert response.status == 201
    assert transport.timeout == 12.5
    assert transport.request is not None
    assert transport.request.headers[X_CA_TIMESTAMP] == "1700000000125"
    assert transport.request.headers[X_CA_NONCE] == "deterministic-nonce"


def test_request_convenience_method_and_base_url_property() -> None:
    transport = RecordingTransport()
    client = ApiGatewayClient(
        "http://example.com:8080/",
        "key",
        "secret",
        transport=transport,
    )

    response = client.request("GET", "/health", query={"verbose": True})

    assert client.base_url == "http://example.com:8080"
    assert response.ok
    assert transport.request is not None
    assert transport.request.canonical_resource == "/health?verbose=True"


def test_client_repr_never_contains_credentials() -> None:
    client = ApiGatewayClient("https://example.com", "visible-key", "highly-secret")

    rendered = repr(client)
    assert "visible-key" not in rendered
    assert "highly-secret" not in rendered
    assert rendered.count("<redacted>") == 2


def test_response_parsing_and_gateway_error_context() -> None:
    response = ApiGatewayResponse(
        401,
        "Unauthorized",
        (
            ("Content-Type", "application/json; charset=utf-8"),
            ("X-Ca-Error-Message", "Invalid Signature"),
        ),
        '{"message":"签名错误"}'.encode(),
        "https://example.com/test",
    )

    assert response.json() == {"message": "签名错误"}
    with pytest.raises(ApiGatewayHTTPError, match="Invalid Signature") as caught:
        response.raise_for_status()
    assert caught.value.response is response


@pytest.mark.parametrize(
    "base_url",
    [
        "example.com",
        "ftp://example.com",
        "https://user:pass@example.com",
        "https://example.com/base-path",
        "https://example.com?query=value",
    ],
)
def test_invalid_base_urls_are_rejected(base_url: str) -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="base_url"):
        ApiGatewayClient(base_url, "key", "secret")


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"app_key": "", "app_secret": "secret"}, "app_key"),
        ({"app_key": "bad\nkey", "app_secret": "secret"}, "app_key"),
        ({"app_key": "key", "app_secret": ""}, "app_secret"),
        ({"app_key": "key", "app_secret": "secret", "timeout": 0}, "timeout"),
        (
            {"app_key": "key", "app_secret": "secret", "signature_method": "MD5"},
            "signature_method",
        ),
        (
            {
                "app_key": "key",
                "app_secret": "secret",
                "ssl_context": ssl.create_default_context(),
                "ca_file": "ca.pem",
            },
            "cannot be used together",
        ),
        (
            {"app_key": "key", "app_secret": "secret", "key_file": "key.pem"},
            "requires cert_file",
        ),
    ],
)
def test_invalid_client_options_are_rejected(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ApiGatewayConfigurationError, match=message):
        ApiGatewayClient("https://example.com", **kwargs)  # type: ignore[arg-type]


def test_client_certificate_requires_https() -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="require an https"):
        ApiGatewayClient("http://example.com", "key", "secret", cert_file="client.pem")


def test_custom_ssl_context_receives_client_certificate() -> None:
    context = Mock(spec=ssl.SSLContext)

    ApiGatewayClient(
        "https://example.com",
        "key",
        "secret",
        ssl_context=context,
        cert_file="client.pem",
        key_file="client.key",
    )

    context.load_cert_chain.assert_called_once_with(certfile="client.pem", keyfile="client.key")


def test_ipv6_authority_is_preserved() -> None:
    client = ApiGatewayClient("http://[::1]:8080", "key", "secret")
    assert client.base_url == "http://[::1]:8080"


@pytest.mark.parametrize(
    ("timestamp", "nonce", "message"),
    [
        ("not-digits", "nonce", "timestamp"),
        ("1700000000000", "", "nonce"),
        ("1700000000000", "bad\nnonce", "nonce"),
    ],
)
def test_invalid_signature_metadata_is_rejected(timestamp: str, nonce: str, message: str) -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    with pytest.raises(ApiGatewayConfigurationError, match=message):
        client.sign(ApiGatewayRequest("GET", "/"), timestamp=timestamp, nonce=nonce)
