from __future__ import annotations

import http.client
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from aliyun_api_gateway import ApiGatewayTransportError
from aliyun_api_gateway.models import SignedRequest
from aliyun_api_gateway.transport import HttpTransport


class _CaptureHandler(BaseHTTPRequestHandler):
    body = b""
    path_seen = ""
    signature_seen = ""

    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        type(self).body = self.rfile.read(content_length)
        type(self).path_seen = self.path
        type(self).signature_seen = self.headers.get("X-Ca-Signature", "")
        self.send_response(202)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"accepted")

    def log_message(self, format: str, *args: object) -> None:
        return


def test_standard_library_transport_sends_exact_bytes() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _CaptureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        signed = SignedRequest(
            method="POST",
            url=f"http://127.0.0.1:{port}/v1/items?q=hello",
            headers={"Content-Type": "application/json", "X-Ca-Signature": "test-signature"},
            body=b'{"ok":true}',
            canonical_resource="/v1/items?q=hello",
            string_to_sign="test",
        )

        response = HttpTransport().send(signed, timeout=2.0, ssl_context=None)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert response.status == 202
    assert response.text() == "accepted"
    assert _CaptureHandler.body == b'{"ok":true}'
    assert _CaptureHandler.path_seen == "/v1/items?q=hello"
    assert _CaptureHandler.signature_seen == "test-signature"


def test_transport_rejects_invalid_url() -> None:
    signed = SignedRequest("GET", "not-a-url", {}, None, "/", "")

    with pytest.raises(ApiGatewayTransportError, match="invalid request URL"):
        HttpTransport().send(signed, timeout=1.0, ssl_context=None)


def test_https_transport_wraps_network_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    closed = False

    class FailingHTTPSConnection:
        def __init__(self, *args: object, **kwargs: object) -> None:
            assert kwargs["context"] is context

        def request(self, *args: object, **kwargs: object) -> None:
            raise OSError("simulated connection failure")

        def close(self) -> None:
            nonlocal closed
            closed = True

    context = ssl.create_default_context()
    monkeypatch.setattr(http.client, "HTTPSConnection", FailingHTTPSConnection)
    signed = SignedRequest("GET", "https://example.com/", {}, None, "/", "")

    with pytest.raises(ApiGatewayTransportError, match="simulated connection failure"):
        HttpTransport().send(signed, timeout=1.0, ssl_context=context)
    assert closed
