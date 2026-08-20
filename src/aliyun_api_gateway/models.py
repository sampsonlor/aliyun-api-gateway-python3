"""Public request and response models."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, TypeAlias
from urllib.parse import urlsplit

from .constants import APPLICATION_JSON
from .exceptions import ApiGatewayConfigurationError, ApiGatewayHTTPError

ScalarParameter: TypeAlias = str | int | float | bool | bytes | None
ParameterValue: TypeAlias = ScalarParameter | Sequence[ScalarParameter]
ParameterInput: TypeAlias = Mapping[str, ParameterValue] | Sequence[tuple[str, ScalarParameter]]

_JSON_UNSET = object()
_HTTP_TOKEN = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")


def _stringify_parameter(value: ScalarParameter) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ApiGatewayConfigurationError("parameter bytes must be valid UTF-8") from exc
    return str(value)


def normalize_parameters(parameters: ParameterInput | None) -> tuple[tuple[str, str], ...]:
    """Normalize mappings or key/value pairs while preserving duplicate keys."""

    if parameters is None:
        return ()

    normalized: list[tuple[str, str]] = []
    if isinstance(parameters, Mapping):
        for raw_key, raw_value in parameters.items():
            key = str(raw_key)
            if isinstance(raw_value, Sequence) and not isinstance(raw_value, (str, bytes)):
                normalized.extend((key, _stringify_parameter(item)) for item in raw_value)
            else:
                normalized.append((key, _stringify_parameter(raw_value)))
    else:
        for pair in parameters:
            if len(pair) != 2:
                raise ApiGatewayConfigurationError("each parameter must be a key/value pair")
            raw_key, raw_value = pair
            normalized.append((str(raw_key), _stringify_parameter(raw_value)))

    return tuple(normalized)


def _validate_header(name: str, value: str) -> None:
    if not _HTTP_TOKEN.fullmatch(name):
        raise ApiGatewayConfigurationError(f"invalid HTTP header name: {name!r}")
    if "\r" in value or "\n" in value:
        raise ApiGatewayConfigurationError(f"HTTP header {name!r} contains a newline")


@dataclass(frozen=True, slots=True)
class ApiGatewayRequest:
    """A request to sign and optionally send through API Gateway."""

    method: str
    path: str
    query: ParameterInput | None = None
    headers: Mapping[str, str] = field(default_factory=dict)
    form: ParameterInput | None = None
    json_body: Any = field(default=_JSON_UNSET, repr=False)
    body: bytes | bytearray | memoryview | str | None = None
    content_type: str | None = None
    accept: str | None = APPLICATION_JSON
    additional_signed_headers: Sequence[str] = ()

    def __post_init__(self) -> None:
        method = self.method.upper()
        if not _HTTP_TOKEN.fullmatch(method):
            raise ApiGatewayConfigurationError(f"invalid HTTP method: {self.method!r}")

        parts = urlsplit(self.path)
        if parts.scheme or parts.netloc or parts.fragment or not parts.path.startswith("/"):
            raise ApiGatewayConfigurationError(
                "path must be an absolute-path reference such as '/v1/items', "
                "optionally with a query"
            )

        body_sources = sum(
            (
                self.form is not None,
                self.json_body is not _JSON_UNSET,
                self.body is not None,
            )
        )
        if body_sources > 1:
            raise ApiGatewayConfigurationError("form, json_body, and body are mutually exclusive")

        clean_headers: dict[str, str] = {}
        for raw_name, raw_value in self.headers.items():
            name, value = str(raw_name), str(raw_value)
            _validate_header(name, value)
            clean_headers[name] = value

        signed_headers = tuple(str(name) for name in self.additional_signed_headers)
        for name in signed_headers:
            if not _HTTP_TOKEN.fullmatch(name):
                raise ApiGatewayConfigurationError(f"invalid signed header name: {name!r}")

        object.__setattr__(self, "method", method)
        object.__setattr__(self, "query", normalize_parameters(self.query))
        object.__setattr__(self, "headers", MappingProxyType(clean_headers))
        if self.form is not None:
            object.__setattr__(self, "form", normalize_parameters(self.form))
        object.__setattr__(self, "additional_signed_headers", signed_headers)

    @property
    def has_json_body(self) -> bool:
        return self.json_body is not _JSON_UNSET


@dataclass(frozen=True, slots=True)
class SignedRequest:
    """An immutable, fully serialized and signed HTTP request."""

    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None
    canonical_resource: str
    string_to_sign: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "headers", MappingProxyType(dict(self.headers)))


@dataclass(frozen=True, slots=True)
class ApiGatewayResponse:
    """An HTTP response returned by the gateway."""

    status: int
    reason: str
    headers: tuple[tuple[str, str], ...]
    body: bytes
    url: str

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    def get_header(self, name: str, default: str | None = None) -> str | None:
        lowered = name.lower()
        for header_name, value in reversed(self.headers):
            if header_name.lower() == lowered:
                return value
        return default

    def text(self, encoding: str | None = None, errors: str = "replace") -> str:
        if encoding is None:
            content_type = self.get_header("Content-Type", "") or ""
            match = re.search(r"charset\s*=\s*[\"']?([^;\s\"']+)", content_type, re.I)
            encoding = match.group(1) if match else "utf-8"
        return self.body.decode(encoding, errors=errors)

    def json(self) -> Any:
        return json.loads(self.text())

    def raise_for_status(self) -> None:
        if not self.ok:
            raise ApiGatewayHTTPError(self)
