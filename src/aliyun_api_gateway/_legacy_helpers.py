"""Functions re-exported under the historical module layout."""

from __future__ import annotations

import time
import uuid
from collections.abc import Mapping
from email.utils import formatdate
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit

from .constants import X_CA_SIGNATURE, X_CA_SIGNATURE_HEADERS
from .models import normalize_parameters
from .signing import (
    build_string_to_sign,
    canonicalize_headers,
    canonicalize_resource,
    content_md5,
    sign_string,
)


def _split_uri(uri: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    parts = urlsplit(uri)
    return parts.path, tuple(parse_qsl(parts.query, keep_blank_values=True))


def _signed_header_names(headers: Mapping[str, str]) -> tuple[str, ...]:
    return tuple(
        sorted(
            name
            for name in headers
            if name.lower().startswith("x-ca-")
            and name.lower() not in {X_CA_SIGNATURE.lower(), X_CA_SIGNATURE_HEADERS.lower()}
        )
    )


def build_sign_str(
    uri: str | None = None,
    method: str | None = None,
    headers: dict[str, str] | None = None,
    body: Mapping[str, Any] | None = None,
) -> str:
    resolved_uri = uri or "/"
    resolved_headers = headers if headers is not None else {}
    path, query = _split_uri(resolved_uri)
    form = normalize_parameters(body)
    signed_names = _signed_header_names(resolved_headers)
    resolved_headers[X_CA_SIGNATURE_HEADERS] = ",".join(signed_names)
    resource = canonicalize_resource(path, query, form)
    return build_string_to_sign(method or "GET", resolved_headers, resource, signed_names)


def build_resource(uri: str = "", body: Mapping[str, Any] | None = None) -> str:
    path, query = _split_uri(uri or "/")
    return canonicalize_resource(path, query, normalize_parameters(body))


def format_header(headers: dict[str, str] | None = None) -> str:
    resolved = headers if headers is not None else {}
    signed_names = _signed_header_names(resolved)
    resolved[X_CA_SIGNATURE_HEADERS] = ",".join(signed_names)
    return canonicalize_headers(resolved, signed_names)


def convert_utf8(value: str | bytes) -> bytes:
    return value if isinstance(value, bytes) else value.encode("utf-8")


def get_md5_base64_str(content: str | bytes | bytearray | memoryview) -> str:
    data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
    return content_md5(data)


def sign_hmac256(source: str, secret: str) -> str:
    return sign_string(source, secret)


def percent_encode(value: Any) -> str:
    return quote(str(value), safe="~")


def get_encode_str(params: Mapping[str, Any]) -> str:
    encoded = "&".join(
        f"{percent_encode(key)}={percent_encode(value)}" for key, value in sorted(params.items())
    )
    return percent_encode(encoded)


def get_iso_8061_date() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def get_iso_8601_date() -> str:
    return get_iso_8061_date()


def get_rfc_2616_date() -> str:
    return formatdate(usegmt=True)


def get_timestamp() -> str:
    return str(int(time.time() * 1000))


def get_uuid() -> str:
    return str(uuid.uuid4())
