"""Canonicalization, serialization, and signature generation."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from .constants import (
    ACCEPT,
    APPLICATION_JSON,
    APPLICATION_OCTET_STREAM,
    BASE_SIGNATURE_HEADERS,
    CONTENT_MD5,
    CONTENT_TYPE,
    DATE,
    FORM_URLENCODED,
    HMAC_SHA1,
    HMAC_SHA256,
    PROTECTED_AUTH_HEADERS,
    X_CA_KEY,
    X_CA_NONCE,
    X_CA_SIGNATURE,
    X_CA_SIGNATURE_HEADERS,
    X_CA_SIGNATURE_METHOD,
    X_CA_TIMESTAMP,
)
from .exceptions import ApiGatewayConfigurationError
from .models import ApiGatewayRequest, SignedRequest

ParameterPairs = Sequence[tuple[str, str]]

_KNOWN_HEADER_NAMES = {
    header.lower(): header
    for header in (
        ACCEPT,
        CONTENT_MD5,
        CONTENT_TYPE,
        DATE,
        X_CA_KEY,
        X_CA_NONCE,
        X_CA_SIGNATURE,
        X_CA_SIGNATURE_HEADERS,
        X_CA_SIGNATURE_METHOD,
        X_CA_TIMESTAMP,
    )
}


def _find_header_name(headers: Mapping[str, str], name: str) -> str | None:
    lowered = name.lower()
    return next((candidate for candidate in headers if candidate.lower() == lowered), None)


def get_header(headers: Mapping[str, str], name: str, default: str = "") -> str:
    actual_name = _find_header_name(headers, name)
    return headers[actual_name] if actual_name is not None else default


def _canonical_header_name(name: str) -> str:
    known = _KNOWN_HEADER_NAMES.get(name.lower())
    if known is not None:
        return known
    if name.lower().startswith("x-ca-"):
        return "-".join(part.capitalize() for part in name.split("-"))
    return name


def _set_header(headers: dict[str, str], name: str, value: str) -> None:
    existing = _find_header_name(headers, name)
    if existing is not None:
        del headers[existing]
    headers[_canonical_header_name(name)] = value


def canonicalize_resource(
    path: str,
    query: ParameterPairs = (),
    form: ParameterPairs = (),
) -> str:
    """Build ``PathAndParameters`` according to the Alibaba Cloud specification.

    When a key occurs more than once, only its first value participates in the
    signature, matching the gateway's documented array-parameter behavior.
    """

    first_values: dict[str, str] = {}
    for key, value in (*query, *form):
        first_values.setdefault(key, value)

    if not first_values:
        return path

    canonical_parameters = []
    for key in sorted(first_values):
        value = first_values[key]
        canonical_parameters.append(key if value == "" else f"{key}={value}")
    return f"{path}?{'&'.join(canonical_parameters)}"


def canonicalize_headers(headers: Mapping[str, str], signed_header_names: Sequence[str]) -> str:
    """Build the sorted custom-header section of ``StringToSign``."""

    lines: list[str] = []
    for name in sorted(signed_header_names):
        actual_name = _find_header_name(headers, name)
        if actual_name is None:
            raise ApiGatewayConfigurationError(f"signed header {name!r} is missing")
        lines.append(f"{actual_name}:{headers[actual_name]}\n")
    return "".join(lines)


def build_string_to_sign(
    method: str,
    headers: Mapping[str, str],
    canonical_resource: str,
    signed_header_names: Sequence[str],
) -> str:
    """Build the seven-field signature input documented by Alibaba Cloud."""

    return "\n".join(
        (
            method.upper(),
            get_header(headers, ACCEPT),
            get_header(headers, CONTENT_MD5),
            get_header(headers, CONTENT_TYPE),
            get_header(headers, DATE),
            f"{canonicalize_headers(headers, signed_header_names)}{canonical_resource}",
        )
    )


def content_md5(body: bytes) -> str:
    """Return the Base64-encoded MD5 digest required by the gateway protocol."""

    digest = hashlib.md5(body, usedforsecurity=False).digest()
    return base64.b64encode(digest).decode("ascii")


def sign_string(source: str, secret: str, method: str = HMAC_SHA256) -> str:
    """HMAC and Base64-encode a canonical signature string."""

    algorithms = {HMAC_SHA256: hashlib.sha256, HMAC_SHA1: hashlib.sha1}
    try:
        algorithm = algorithms[method]
    except KeyError as exc:
        raise ApiGatewayConfigurationError(
            f"unsupported signature method {method!r}; use {HMAC_SHA256!r} or {HMAC_SHA1!r}"
        ) from exc
    digest = hmac.new(secret.encode("utf-8"), source.encode("utf-8"), algorithm).digest()
    return base64.b64encode(digest).decode("ascii")


@dataclass(frozen=True, slots=True)
class _PreparedPayload:
    path: str
    query: tuple[tuple[str, str], ...]
    form: tuple[tuple[str, str], ...]
    body: bytes | None
    inferred_content_type: str | None


def _prepare_payload(request: ApiGatewayRequest) -> _PreparedPayload:
    parts = urlsplit(request.path)
    embedded_query = tuple(parse_qsl(parts.query, keep_blank_values=True))
    normalized_query = cast(tuple[tuple[str, str], ...], request.query)
    query = (*embedded_query, *normalized_query)

    form: tuple[tuple[str, str], ...] = ()
    body: bytes | None = None
    inferred_content_type: str | None = None

    if request.form is not None:
        form = cast(tuple[tuple[str, str], ...], request.form)
        body = urlencode(form).encode("utf-8")
        inferred_content_type = FORM_URLENCODED
    elif request.has_json_body:
        try:
            body = json.dumps(
                request.json_body,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ApiGatewayConfigurationError(f"json_body is not serializable: {exc}") from exc
        inferred_content_type = APPLICATION_JSON
    elif request.body is not None:
        if isinstance(request.body, str):
            body = request.body.encode("utf-8")
        else:
            body = bytes(request.body)
        inferred_content_type = APPLICATION_OCTET_STREAM

    return _PreparedPayload(parts.path, tuple(query), form, body, inferred_content_type)


def _resolve_header_value(
    headers: Mapping[str, str], explicit: str | None, name: str, inferred: str | None = None
) -> str | None:
    existing_name = _find_header_name(headers, name)
    existing = headers[existing_name] if existing_name is not None else None
    if explicit is not None and existing is not None and explicit != existing:
        raise ApiGatewayConfigurationError(
            f"{name} was configured twice with different values: {explicit!r} and {existing!r}"
        )
    return explicit if explicit is not None else existing if existing is not None else inferred


def sign_request(
    *,
    request: ApiGatewayRequest,
    base_url: str,
    app_key: str,
    app_secret: str,
    signature_method: str,
    timestamp: str,
    nonce: str,
) -> SignedRequest:
    """Serialize and sign a request without performing network I/O."""

    payload = _prepare_payload(request)
    headers: dict[str, str] = {}
    for name, value in request.headers.items():
        _set_header(headers, name, value)

    for name in headers:
        if name.lower() in PROTECTED_AUTH_HEADERS:
            raise ApiGatewayConfigurationError(
                f"request headers cannot override generated authentication header {name!r}"
            )

    accept = _resolve_header_value(headers, request.accept, ACCEPT)
    content_type = _resolve_header_value(
        headers, request.content_type, CONTENT_TYPE, payload.inferred_content_type
    )
    if accept is not None:
        _set_header(headers, ACCEPT, accept)
    if content_type is not None:
        _set_header(headers, CONTENT_TYPE, content_type)

    if payload.body not in (None, b"") and request.form is None:
        calculated_md5 = content_md5(payload.body)
        supplied_md5 = get_header(headers, CONTENT_MD5)
        if supplied_md5 and supplied_md5 != calculated_md5:
            raise ApiGatewayConfigurationError(
                "Content-MD5 does not match the exact serialized request body"
            )
        _set_header(headers, CONTENT_MD5, calculated_md5)

    _set_header(headers, X_CA_TIMESTAMP, timestamp)
    _set_header(headers, X_CA_KEY, app_key)
    _set_header(headers, X_CA_NONCE, nonce)
    _set_header(headers, X_CA_SIGNATURE_METHOD, signature_method)

    signed_names = {
        name
        for name in headers
        if name.lower().startswith("x-ca-")
        and name.lower() not in {X_CA_SIGNATURE.lower(), X_CA_SIGNATURE_HEADERS.lower()}
    }
    for requested_name in request.additional_signed_headers:
        if requested_name.lower() in BASE_SIGNATURE_HEADERS:
            raise ApiGatewayConfigurationError(
                f"{requested_name!r} is already a fixed field in StringToSign"
            )
        actual_name = _find_header_name(headers, requested_name)
        if actual_name is None:
            raise ApiGatewayConfigurationError(
                f"additional signed header {requested_name!r} is not present in request headers"
            )
        signed_names.add(actual_name)

    sorted_signed_names = tuple(sorted(signed_names))
    _set_header(headers, X_CA_SIGNATURE_HEADERS, ",".join(sorted_signed_names))

    canonical_resource = canonicalize_resource(payload.path, payload.query, payload.form)
    string_to_sign = build_string_to_sign(
        request.method, headers, canonical_resource, sorted_signed_names
    )
    _set_header(headers, X_CA_SIGNATURE, sign_string(string_to_sign, app_secret, signature_method))

    encoded_path = quote(payload.path, safe="/%:@-._~!$&'()*+,;=")
    encoded_query = urlencode(payload.query)
    target = encoded_path if not encoded_query else f"{encoded_path}?{encoded_query}"
    return SignedRequest(
        method=request.method,
        url=f"{base_url}{target}",
        headers=headers,
        body=payload.body,
        canonical_resource=canonical_resource,
        string_to_sign=string_to_sign,
    )
