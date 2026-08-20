"""Compatibility implementation for the historical demo/package API."""

from __future__ import annotations

import json
import ssl
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlencode, urlsplit

from .client import ApiGatewayClient
from .constants import (
    APPLICATION_JSON,
    FORM_URLENCODED,
)
from .exceptions import ApiGatewayConfigurationError
from .models import ApiGatewayRequest, SignedRequest
from .transport import HttpTransport


def _header_exists(headers: Mapping[str, str], name: str) -> bool:
    lowered = name.lower()
    return any(candidate.lower() == lowered for candidate in headers)


def _legacy_timeout(value: float | int | None, fallback: float = 30.0) -> float:
    """Convert the legacy millisecond timeout to standard-library seconds."""

    if value is None:
        return fallback
    timeout = float(value) / 1000.0
    if timeout <= 0:
        raise ApiGatewayConfigurationError("legacy time_out must be greater than zero milliseconds")
    return timeout


def _base_url(host: str | None, protocol: str) -> str:
    if not host:
        raise ApiGatewayConfigurationError("legacy Request.host is required")
    if "://" in host:
        return host.rstrip("/")
    return f"{protocol}://{host}".rstrip("/")


class Request:
    """Mutable request model compatible with Alibaba Cloud's historical demo."""

    content_md5 = "Content-MD5"
    content_length = "Content-Length"
    content_type = "Content-Type"

    def __init__(
        self,
        host: str | None = None,
        protocol: str = "http",
        headers: Mapping[str, str] | None = None,
        url: str | None = None,
        method: str | None = None,
        time_out: int | float | None = None,
    ) -> None:
        self.__host = host
        self.__url = url
        self.__method = method
        self.__time_out = time_out
        self.__headers = dict(headers or {})
        self.__body: Any = None
        self.__content_type: str | None = None
        self.__query_str: str | None = None
        self.__protocol = protocol
        self.__key_file: str | None = None
        self.__cert_file: str | None = None

    def get_protocol(self) -> str:
        return self.__protocol

    def set_protocol(self, protocol: str) -> None:
        self.__protocol = protocol

    def get_method(self) -> str | None:
        return self.__method

    def set_method(self, method: str) -> None:
        self.__method = method

    def get_host(self) -> str | None:
        return self.__host

    def set_host(self, host: str) -> None:
        self.__host = host

    def get_url(self) -> str | None:
        return self.__url

    def set_url(self, url: str) -> None:
        self.__url = url

    def get_time_out(self) -> int | float | None:
        return self.__time_out

    def set_time_out(self, time_out: int | float) -> None:
        self.__time_out = time_out

    def get_content_type(self) -> str | None:
        return self.__content_type

    def set_content_type(self, content_type: str) -> None:
        self.__content_type = content_type

    def get_headers(self) -> dict[str, str]:
        return self.__headers

    def set_headers(self, headers: Mapping[str, str] | None = None) -> None:
        self.__headers = dict(headers or {})

    def get_query_str(self) -> str | None:
        return self.__query_str

    def set_query_str(self, query_str: str | None = None) -> None:
        self.__query_str = query_str

    def set_body(self, body: Any) -> None:
        self.__body = body

    def get_body(self) -> Any:
        return self.__body

    def set_key_file(self, key_file: str | None) -> None:
        self.__key_file = key_file

    def get_key_file(self) -> str | None:
        return self.__key_file

    def set_cert_file(self, cert_file: str | None) -> None:
        self.__cert_file = cert_file

    def get_cert_file(self) -> str | None:
        return self.__cert_file


def _modern_request(request: Request) -> ApiGatewayRequest:
    method = request.get_method()
    path = request.get_url()
    if method is None or path is None:
        raise ApiGatewayConfigurationError("legacy Request.method and Request.url are required")

    headers = request.get_headers()
    accept = None if _header_exists(headers, "Accept") else APPLICATION_JSON
    configured_content_type = request.get_content_type()
    if configured_content_type is None and not _header_exists(headers, "Content-Type"):
        configured_content_type = APPLICATION_JSON

    body = request.get_body()
    content_type_base = (configured_content_type or "").split(";", 1)[0].strip().lower()
    kwargs: dict[str, Any] = {
        "headers": headers,
        "accept": accept,
        "content_type": configured_content_type,
    }

    if (
        body is not None
        and method.upper() in {"GET", "DELETE", "HEAD", "OPTIONS"}
        and isinstance(body, Mapping)
    ):
        kwargs["query"] = body
    elif body is not None and content_type_base == FORM_URLENCODED:
        kwargs["form"] = body
    elif body is not None and content_type_base == APPLICATION_JSON:
        kwargs["json_body"] = body
    elif body is not None:
        kwargs["body"] = body

    return ApiGatewayRequest(method=method, path=path, **kwargs)


class DefaultClient:
    """Backwards-compatible facade backed by :class:`ApiGatewayClient`."""

    def __init__(
        self,
        app_key: str | None = None,
        app_secret: str | None = None,
        time_out: int | float | None = None,
    ) -> None:
        self.__app_key = app_key
        self.__app_secret = app_secret
        self.__time_out = time_out

    def _client(self, request: Request) -> ApiGatewayClient:
        if self.__app_key is None or self.__app_secret is None:
            raise ApiGatewayConfigurationError("app_key and app_secret are required")
        return ApiGatewayClient(
            _base_url(request.get_host(), request.get_protocol()),
            self.__app_key,
            self.__app_secret,
            timeout=_legacy_timeout(request.get_time_out() or self.__time_out),
            cert_file=request.get_cert_file(),
            key_file=request.get_key_file(),
        )

    def build_headers(self, request: Request | None = None) -> dict[str, str]:
        if request is None:
            raise ApiGatewayConfigurationError("request is required")
        return dict(self._client(request).sign(_modern_request(request)).headers)

    def execute(self, request: Request | None = None) -> tuple[int, list[tuple[str, str]], bytes]:
        if request is None:
            raise ApiGatewayConfigurationError("request is required")
        response = self._client(request).send(_modern_request(request))
        return response.status, list(response.headers), response.body


class Response(Request):
    """Compatibility transport for callers that instantiated ``Response`` directly."""

    def __init__(
        self,
        host: str | None = None,
        url: str | None = None,
        method: str = "GET",
        headers: Mapping[str, str] | None = None,
        protocol: str = "http",
        content_type: str | None = None,
        content: Any = None,
        port: int | None = None,
        key_file: str | None = None,
        cert_file: str | None = None,
        time_out: int | float | None = None,
    ) -> None:
        super().__init__(host, protocol, headers, url, method, time_out)
        self.__ssl_enable = protocol == "https"
        self.__port = port
        self.set_body(content)
        if content_type is not None:
            self.set_content_type(content_type)
        self.set_key_file(key_file)
        self.set_cert_file(cert_file)

    def set_ssl_enable(self, enable: bool) -> None:
        self.__ssl_enable = enable

    def get_ssl_enable(self) -> bool:
        return self.__ssl_enable

    def parse_host(self) -> str:
        return urlsplit(_base_url(self.get_host(), self.get_protocol())).hostname or ""

    def _send(self, protocol: str) -> tuple[int, list[tuple[str, str]], bytes]:
        base = _base_url(self.get_host(), protocol)
        parsed = urlsplit(base)
        authority = parsed.netloc
        if self.__port is not None:
            authority = f"{parsed.hostname}:{self.__port}"
        base = f"{protocol}://{authority}"

        content_type = self.get_content_type()
        body = self.get_body()
        if body is not None and (content_type or "").split(";", 1)[0] == FORM_URLENCODED:
            body_bytes = urlencode(body).encode("utf-8")
        elif body is not None and (content_type or "").split(";", 1)[0] == APPLICATION_JSON:
            body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        elif isinstance(body, str):
            body_bytes = body.encode("utf-8")
        elif body is None:
            body_bytes = None
        else:
            body_bytes = bytes(body)

        url = self.get_url()
        if url is None:
            raise ApiGatewayConfigurationError("legacy Response.url is required")
        signed = SignedRequest(
            method=self.get_method() or "GET",
            url=f"{base}{url}",
            headers=self.get_headers(),
            body=body_bytes,
            canonical_resource="",
            string_to_sign="",
        )
        context = None
        if protocol == "https":
            context = ssl.create_default_context()
            cert_file = self.get_cert_file()
            if cert_file is not None:
                context.load_cert_chain(cert_file, self.get_key_file())
        response = HttpTransport().send(
            signed,
            timeout=_legacy_timeout(self.get_time_out()),
            ssl_context=context,
        )
        return response.status, list(response.headers), response.body

    def get_response(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self.get_https_response() if self.get_ssl_enable() else self.get_http_response()

    def get_response_object(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self.get_response()

    def get_http_response(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self._send("http")

    def get_http_response_object(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self.get_http_response()

    def get_https_response(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self._send("https")

    def get_https_response_object(self) -> tuple[int, list[tuple[str, str]], bytes]:
        return self.get_https_response()
