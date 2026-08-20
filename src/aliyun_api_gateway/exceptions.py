"""Exceptions raised by the client."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import ApiGatewayResponse


class ApiGatewayError(Exception):
    """Base exception for this package."""


class ApiGatewayConfigurationError(ApiGatewayError, ValueError):
    """The client or request configuration is invalid."""


class ApiGatewayTransportError(ApiGatewayError):
    """The HTTP request could not be completed."""


class ApiGatewayHTTPError(ApiGatewayError):
    """The gateway returned a non-success HTTP status."""

    def __init__(self, response: ApiGatewayResponse) -> None:
        gateway_message = response.get_header("X-Ca-Error-Message")
        message = f"HTTP {response.status} {response.reason}".rstrip()
        if gateway_message:
            message = f"{message}: {gateway_message}"
        super().__init__(message)
        self.response = response
