from __future__ import annotations

import pytest

from aliyun_api_gateway import ApiGatewayConfigurationError, ApiGatewayRequest, ApiGatewayResponse
from aliyun_api_gateway.models import normalize_parameters


def test_parameter_normalization_supports_lists_none_and_utf8_bytes() -> None:
    assert normalize_parameters({"many": [1, None], "bytes": "你好".encode()}) == (
        ("many", "1"),
        ("many", ""),
        ("bytes", "你好"),
    )
    assert normalize_parameters(None) == ()


def test_invalid_parameter_bytes_are_rejected() -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="valid UTF-8"):
        normalize_parameters({"bad": b"\xff"})


def test_malformed_parameter_pair_is_rejected() -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="key/value pair"):
        normalize_parameters([("one", "two", "three")])  # type: ignore[list-item]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"method": "bad method", "path": "/"}, "HTTP method"),
        ({"method": "GET", "path": "relative"}, "absolute-path"),
        ({"method": "GET", "path": "https://example.com/"}, "absolute-path"),
        ({"method": "GET", "path": "/path#fragment"}, "absolute-path"),
        ({"method": "GET", "path": "/", "headers": {"Bad Header": "x"}}, "header name"),
        ({"method": "GET", "path": "/", "headers": {"X-Test": "bad\nvalue"}}, "newline"),
        (
            {"method": "GET", "path": "/", "additional_signed_headers": ("Bad Header",)},
            "signed header name",
        ),
    ],
)
def test_invalid_request_metadata_is_rejected(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ApiGatewayConfigurationError, match=message):
        ApiGatewayRequest(**kwargs)  # type: ignore[arg-type]


def test_form_parameters_are_normalized_during_request_creation() -> None:
    request = ApiGatewayRequest("POST", "/", form={"a": [1, 2]})
    assert request.form == (("a", "1"), ("a", "2"))


def test_response_header_defaults_encoding_override_and_success_status() -> None:
    response = ApiGatewayResponse(
        204, "", (("X-Test", "first"), ("x-test", "last")), b"caf\xe9", "http://x"
    )

    assert response.get_header("X-Test") == "last"
    assert response.get_header("Missing", "fallback") == "fallback"
    assert response.text("latin-1") == "café"
    assert response.ok
    response.raise_for_status()
