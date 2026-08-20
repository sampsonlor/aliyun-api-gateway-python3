"""Standard-library HTTP transport with certificate verification enabled by default."""

from __future__ import annotations

import http.client
import ssl
from typing import Protocol
from urllib.parse import urlsplit, urlunsplit

from .exceptions import ApiGatewayTransportError
from .models import ApiGatewayResponse, SignedRequest


class Transport(Protocol):
    """A minimal injectable transport interface."""

    def send(
        self,
        request: SignedRequest,
        *,
        timeout: float,
        ssl_context: ssl.SSLContext | None,
    ) -> ApiGatewayResponse: ...


class HttpTransport:
    """Send one request per verified HTTP(S) connection."""

    def send(
        self,
        request: SignedRequest,
        *,
        timeout: float,
        ssl_context: ssl.SSLContext | None,
    ) -> ApiGatewayResponse:
        parsed = urlsplit(request.url)
        if parsed.scheme not in {"http", "https"} or parsed.hostname is None:
            raise ApiGatewayTransportError(f"invalid request URL: {request.url!r}")

        target = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        connection: http.client.HTTPConnection
        if parsed.scheme == "https":
            connection = http.client.HTTPSConnection(
                parsed.hostname,
                parsed.port,
                timeout=timeout,
                context=ssl_context or ssl.create_default_context(),
            )
        else:
            connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)

        try:
            connection.request(
                request.method,
                target,
                body=request.body,
                headers=dict(request.headers),
            )
            response = connection.getresponse()
            body = response.read()
            return ApiGatewayResponse(
                status=response.status,
                reason=response.reason or "",
                headers=tuple(response.getheaders()),
                body=body,
                url=request.url,
            )
        except (OSError, http.client.HTTPException) as exc:
            raise ApiGatewayTransportError(
                f"{request.method} request to {parsed.hostname!r} failed: {exc}"
            ) from exc
        finally:
            connection.close()
