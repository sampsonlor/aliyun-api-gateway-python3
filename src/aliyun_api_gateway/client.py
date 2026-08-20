"""High-level API Gateway client."""

from __future__ import annotations

import ssl
import time
import uuid
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from .constants import HMAC_SHA1, HMAC_SHA256
from .exceptions import ApiGatewayConfigurationError
from .models import ApiGatewayRequest, ApiGatewayResponse, SignedRequest
from .signing import sign_request
from .transport import HttpTransport, Transport


class ApiGatewayClient:
    """Sign and send requests authenticated with an APP Key and APP Secret."""

    def __init__(
        self,
        base_url: str,
        app_key: str,
        app_secret: str,
        *,
        timeout: float = 30.0,
        signature_method: str = HMAC_SHA256,
        transport: Transport | None = None,
        ssl_context: ssl.SSLContext | None = None,
        ca_file: str | None = None,
        cert_file: str | None = None,
        key_file: str | None = None,
        clock: Callable[[], float] = time.time,
        nonce_factory: Callable[[], str] = lambda: str(uuid.uuid4()),
    ) -> None:
        parsed = urlsplit(base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.hostname is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
        ):
            raise ApiGatewayConfigurationError(
                "base_url must contain only an http(s) scheme and authority, for example "
                "'https://example.com'"
            )
        if not app_key or "\r" in app_key or "\n" in app_key:
            raise ApiGatewayConfigurationError("app_key must be a non-empty single-line string")
        if not app_secret:
            raise ApiGatewayConfigurationError("app_secret must be non-empty")
        if timeout <= 0:
            raise ApiGatewayConfigurationError("timeout must be greater than zero seconds")
        if signature_method not in {HMAC_SHA256, HMAC_SHA1}:
            raise ApiGatewayConfigurationError(
                f"signature_method must be {HMAC_SHA256!r} or {HMAC_SHA1!r}"
            )
        if ssl_context is not None and ca_file is not None:
            raise ApiGatewayConfigurationError("ssl_context and ca_file cannot be used together")
        if key_file is not None and cert_file is None:
            raise ApiGatewayConfigurationError("key_file requires cert_file")
        if cert_file is not None and parsed.scheme != "https":
            raise ApiGatewayConfigurationError("client certificates require an https base_url")

        context = ssl_context
        if parsed.scheme == "https" and context is None:
            context = ssl.create_default_context(cafile=ca_file)
        if cert_file is not None:
            if context is None:  # pragma: no cover - guarded by validation and https setup above
                raise ApiGatewayConfigurationError(
                    "an SSL context is required for a client certificate"
                )
            context.load_cert_chain(certfile=cert_file, keyfile=key_file)

        authority = parsed.hostname
        if ":" in authority:
            authority = f"[{authority}]"
        if parsed.port is not None:
            authority = f"{authority}:{parsed.port}"
        self._base_url = f"{parsed.scheme}://{authority}"
        self._app_key = app_key
        self.__app_secret = app_secret
        self._timeout = float(timeout)
        self._signature_method = signature_method
        self._transport = transport or HttpTransport()
        self._ssl_context = context
        self._clock = clock
        self._nonce_factory = nonce_factory

    @property
    def base_url(self) -> str:
        return self._base_url

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(base_url={self._base_url!r}, "
            f"app_key='<redacted>', app_secret='<redacted>')"
        )

    def sign(
        self,
        request: ApiGatewayRequest,
        *,
        timestamp: str | int | None = None,
        nonce: str | None = None,
    ) -> SignedRequest:
        """Return the exact serialized request and signature without sending it."""

        resolved_timestamp = str(int(self._clock() * 1000)) if timestamp is None else str(timestamp)
        resolved_nonce = self._nonce_factory() if nonce is None else str(nonce)
        if not resolved_timestamp.isdigit():
            raise ApiGatewayConfigurationError("timestamp must contain milliseconds as digits")
        if not resolved_nonce or "\r" in resolved_nonce or "\n" in resolved_nonce:
            raise ApiGatewayConfigurationError("nonce must be a non-empty single-line string")

        return sign_request(
            request=request,
            base_url=self._base_url,
            app_key=self._app_key,
            app_secret=self.__app_secret,
            signature_method=self._signature_method,
            timestamp=resolved_timestamp,
            nonce=resolved_nonce,
        )

    def send(self, request: ApiGatewayRequest) -> ApiGatewayResponse:
        """Sign and send a request.

        HTTP error statuses are returned normally. Call ``response.raise_for_status()``
        when exception-based status handling is desired.
        """

        signed = self.sign(request)
        return self._transport.send(
            signed,
            timeout=self._timeout,
            ssl_context=self._ssl_context,
        )

    def request(self, method: str, path: str, **kwargs: Any) -> ApiGatewayResponse:
        """Construct, sign, and send an :class:`ApiGatewayRequest`."""

        return self.send(ApiGatewayRequest(method=method, path=path, **kwargs))
