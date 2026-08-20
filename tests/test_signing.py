from __future__ import annotations

import pytest

from aliyun_api_gateway import ApiGatewayClient, ApiGatewayConfigurationError, ApiGatewayRequest
from aliyun_api_gateway.constants import (
    ACCEPT,
    CONTENT_MD5,
    CONTENT_TYPE,
    DATE,
    HMAC_SHA1,
    X_CA_KEY,
    X_CA_NONCE,
    X_CA_SIGNATURE,
    X_CA_SIGNATURE_METHOD,
    X_CA_TIMESTAMP,
)
from aliyun_api_gateway.signing import (
    build_string_to_sign,
    canonicalize_headers,
    canonicalize_resource,
    sign_string,
)


def test_documented_aliyun_string_to_sign_example() -> None:
    headers = {
        ACCEPT: "application/json; charset=utf-8",
        CONTENT_TYPE: "application/x-www-form-urlencoded; charset=utf-8",
        DATE: "Wed, 09 May 2018 13:30:29 GMT+00:00",
        X_CA_KEY: "203753385",
        X_CA_NONCE: "c9f15cbf-f4ac-4a6c-b54d-f51abf4b5b44",
        X_CA_SIGNATURE_METHOD: "HmacSHA256",
        X_CA_TIMESTAMP: "1525872629832",
    }
    signed_names = tuple(sorted(name for name in headers if name.startswith("X-Ca-")))
    resource = canonicalize_resource(
        "/http2test/test",
        (("param1", "test"),),
        (("username", "xiaoming"), ("password", "123456789")),
    )

    assert resource == "/http2test/test?param1=test&password=123456789&username=xiaoming"
    assert build_string_to_sign("POST", headers, resource, signed_names) == (
        "POST\n"
        "application/json; charset=utf-8\n"
        "\n"
        "application/x-www-form-urlencoded; charset=utf-8\n"
        "Wed, 09 May 2018 13:30:29 GMT+00:00\n"
        "X-Ca-Key:203753385\n"
        "X-Ca-Nonce:c9f15cbf-f4ac-4a6c-b54d-f51abf4b5b44\n"
        "X-Ca-Signature-Method:HmacSHA256\n"
        "X-Ca-Timestamp:1525872629832\n"
        "/http2test/test?param1=test&password=123456789&username=xiaoming"
    )


def test_hmac_sha256_known_vector() -> None:
    assert sign_string("The quick brown fox jumps over the lazy dog", "key") == (
        "97yD9DBThCSxMpjmqm+xQ+9NWaFJRhdZl0edvC0aPNg="
    )


def test_hmac_sha1_and_unknown_algorithm() -> None:
    assert sign_string("source", "secret", HMAC_SHA1) == "Jv4yi8SobFhg5t1C7nWLbhBSFZQ="
    with pytest.raises(ApiGatewayConfigurationError, match="unsupported signature method"):
        sign_string("source", "secret", "HmacMD5")


def test_missing_canonical_header_is_rejected() -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="is missing"):
        canonicalize_headers({}, ("X-Custom",))


def test_json_is_serialized_once_and_md5_matches_sent_bytes() -> None:
    client = ApiGatewayClient("https://example.com", "test-key", "test-secret")
    signed = client.sign(
        ApiGatewayRequest("POST", "/messages", json_body={"message": "你好"}),
        timestamp="1700000000000",
        nonce="fixed-nonce",
    )

    assert signed.body == '{"message":"你好"}'.encode()
    assert signed.headers[CONTENT_MD5] == "Rd7ahXyo/TghhUKJa1PzWA=="
    assert signed.headers[X_CA_SIGNATURE]
    assert "Rd7ahXyo/TghhUKJa1PzWA==" in signed.string_to_sign


def test_query_values_are_signed_raw_but_transmitted_encoded() -> None:
    client = ApiGatewayClient("https://example.com", "test-key", "test-secret")
    signed = client.sign(
        ApiGatewayRequest(
            "GET",
            "/places?existing=first",
            query=(("city", "杭州 西湖"), ("empty", ""), ("existing", "ignored")),
        ),
        timestamp="1700000000000",
        nonce="fixed-nonce",
    )

    assert signed.canonical_resource == "/places?city=杭州 西湖&empty&existing=first"
    assert "city=%E6%9D%AD%E5%B7%9E+%E8%A5%BF%E6%B9%96" in signed.url
    assert signed.url.count("existing=") == 2


def test_duplicate_parameter_uses_first_value_in_signature() -> None:
    assert (
        canonicalize_resource("/items", (("b", ""), ("a", "first"), ("a", "second")))
        == "/items?a=first&b"
    )


def test_generated_auth_headers_cannot_be_overridden() -> None:
    client = ApiGatewayClient("https://example.com", "test-key", "test-secret")
    request = ApiGatewayRequest("GET", "/", headers={"x-ca-key": "attacker-value"})

    with pytest.raises(ApiGatewayConfigurationError, match="cannot override"):
        client.sign(request)


def test_conflicting_body_sources_are_rejected() -> None:
    with pytest.raises(ApiGatewayConfigurationError, match="mutually exclusive"):
        ApiGatewayRequest("POST", "/", form={"a": "1"}, json_body={"a": 1})


def test_mismatched_user_supplied_content_md5_is_rejected() -> None:
    client = ApiGatewayClient("https://example.com", "test-key", "test-secret")
    request = ApiGatewayRequest(
        "POST",
        "/",
        headers={CONTENT_MD5: "wrong"},
        body=b"payload",
    )

    with pytest.raises(ApiGatewayConfigurationError, match="does not match"):
        client.sign(request)


def test_form_body_is_encoded_but_original_values_are_signed() -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    signed = client.sign(
        ApiGatewayRequest("POST", "/form", form={"name": "张 三", "blank": None}),
        timestamp="1700000000000",
        nonce="nonce",
    )

    assert signed.body == b"name=%E5%BC%A0+%E4%B8%89&blank="
    assert signed.canonical_resource == "/form?blank&name=张 三"
    assert CONTENT_MD5 not in signed.headers


def test_raw_text_body_uses_utf8_and_accept_can_be_omitted() -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    signed = client.sign(
        ApiGatewayRequest("PUT", "/raw", body="你好", accept=None),
        timestamp="1700000000000",
        nonce="nonce",
    )

    assert signed.body == "你好".encode()
    assert ACCEPT not in signed.headers
    assert signed.headers[CONTENT_TYPE] == "application/octet-stream"


def test_non_serializable_json_is_rejected() -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    with pytest.raises(ApiGatewayConfigurationError, match="not serializable"):
        client.sign(ApiGatewayRequest("POST", "/", json_body={"bad": object()}))


def test_conflicting_content_type_is_rejected() -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    request = ApiGatewayRequest(
        "POST",
        "/",
        headers={"content-type": "text/plain"},
        body=b"payload",
        content_type="application/octet-stream",
    )
    with pytest.raises(ApiGatewayConfigurationError, match="configured twice"):
        client.sign(request)


def test_matching_md5_and_custom_signed_headers_are_accepted() -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    signed = client.sign(
        ApiGatewayRequest(
            "POST",
            "/",
            headers={
                "content-md5": "Mhw89IbtUJFk7eweGYH+yA==",
                "x-ca-stage": "RELEASE",
                "X-Business-Id": "42",
            },
            body=b"payload",
            additional_signed_headers=("X-Business-Id",),
        ),
        timestamp="1700000000000",
        nonce="nonce",
    )

    assert signed.headers[CONTENT_MD5] == "Mhw89IbtUJFk7eweGYH+yA=="
    assert signed.headers["X-Ca-Stage"] == "RELEASE"
    assert "X-Business-Id:42\n" in signed.string_to_sign


@pytest.mark.parametrize(
    ("additional", "message"),
    [
        (("Content-Type",), "fixed field"),
        (("X-Missing",), "is not present"),
    ],
)
def test_invalid_additional_signed_headers_are_rejected(
    additional: tuple[str, ...], message: str
) -> None:
    client = ApiGatewayClient("https://example.com", "key", "secret")
    request = ApiGatewayRequest("GET", "/", additional_signed_headers=additional)
    with pytest.raises(ApiGatewayConfigurationError, match=message):
        client.sign(request)
