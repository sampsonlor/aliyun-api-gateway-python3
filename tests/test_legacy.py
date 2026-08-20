from __future__ import annotations

from aliyun.api.gateway.sdk import client as aliyun_client
from aliyun.api.gateway.sdk.auth import signature_composer
from aliyun.api.gateway.sdk.common import constant
from aliyun.api.gateway.sdk.http import request as aliyun_request
from com.aliyun.api.gateway.sdk import client as com_client
from com.aliyun.api.gateway.sdk.http import request as com_request


def test_both_historical_import_roots_resolve_to_compatibility_api() -> None:
    assert aliyun_client.DefaultClient is com_client.DefaultClient
    assert aliyun_request.Request is com_request.Request
    assert constant.X_CA_SIGNATURE_Method == constant.X_CA_SIGNATURE_METHOD
    assert constant.HEADER == "HEAD"


def test_legacy_requests_do_not_share_mutable_default_headers() -> None:
    first = aliyun_request.Request()
    second = aliyun_request.Request()
    first.get_headers()["X-Test"] = "one"

    assert "X-Test" not in second.get_headers()


def test_legacy_json_request_builds_complete_signature_headers() -> None:
    request = aliyun_request.Request(
        host="https://example.com",
        protocol=constant.HTTPS,
        url="/v1/items",
        method=constant.POST,
        time_out=30_000,
    )
    request.set_body({"name": "测试"})
    request.set_content_type(constant.CONTENT_TYPE_JSON)

    headers = aliyun_client.DefaultClient("app-key", "app-secret").build_headers(request)

    assert headers[constant.X_CA_KEY] == "app-key"
    assert headers[constant.X_CA_SIGNATURE]
    assert headers[constant.HTTP_HEADER_CONTENT_MD5]
    assert constant.X_CA_SIGNATURE_METHOD in headers
    assert constant.X_CA_SIGNATURE_HEADERS in headers


def test_legacy_signature_resource_handles_blank_and_equals_values() -> None:
    assert signature_composer._build_resource("/items?a=x%3Dy&blank") == "/items?a=x=y&blank"
