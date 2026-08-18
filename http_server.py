"""Loopback HTTP JSON server for SecAgent."""

from __future__ import annotations

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import unquote, urlparse

from constants import API_VERSION, DEFAULT_HOST, MAX_BODY_BYTES, SERVICE_NAME
from service import ToolError, to_jsonable

DispatchFn = Callable[[str, dict[str, Any]], Any]


class BridgeHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 32

    def __init__(
        self,
        address: tuple[str, int],
        token: str,
        tools: list[dict[str, Any]],
        dispatch: DispatchFn,
        service_name: str = SERVICE_NAME,
    ) -> None:
        super().__init__(address, BridgeRequestHandler)
        self.bridge_token = token
        self.bridge_tools = tools
        self.bridge_dispatch = dispatch
        self.bridge_name = service_name


class BridgeRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, {
                "apiVersion": API_VERSION,
                "name": self.server.bridge_name,
                "status": "ok",
            })
            return
        if parsed.path == "/tools":
            if not self._authorized():
                self._send(401, {"ok": False, "error": "未授权"})
                return
            self._send(200, {"apiVersion": API_VERSION, "tools": self.server.bridge_tools})
            return
        self._send(404, {"ok": False, "error": "找不到接口"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        prefix = "/tools/"
        if not parsed.path.startswith(prefix) or parsed.path == prefix:
            self._send(404, {"ok": False, "error": "找不到接口"})
            return
        if not self._authorized():
            self._send(401, {"ok": False, "error": "未授权"})
            return
        name = unquote(parsed.path[len(prefix):])
        if "/" in name or not name:
            self._send(404, {"ok": False, "error": "工具名无效"})
            return
        try:
            args = self._read_json_body()
        except ToolError as error:
            self._send(error.status, {"ok": False, "error": str(error)})
            return
        try:
            result = self.server.bridge_dispatch(name, args)
        except ToolError as error:
            self._send(error.status, {"ok": False, "error": str(error)})
            return
        except Exception as error:  # noqa: BLE001
            self._send(500, {"ok": False, "error": str(error) or "工具执行失败"})
            return
        self._send(200, {"ok": True, "result": to_jsonable(result)})

    def _authorized(self) -> bool:
        expected = getattr(self.server, "bridge_token", "") or ""
        if not expected:
            return False
        provided = self._extract_token()
        expected_bytes = expected.encode("utf-8")
        provided_bytes = provided.encode("utf-8")
        if len(expected_bytes) != len(provided_bytes):
            return False
        return secrets.compare_digest(expected_bytes, provided_bytes)

    def _extract_token(self) -> str:
        authorization = self.headers.get("Authorization", "")
        if authorization.lower().startswith("bearer "):
            return authorization[7:].strip()
        return (self.headers.get("X-SecAgent-Token") or "").strip()

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = int(length_raw or "0")
        except ValueError as error:
            raise ToolError("Content-Length 无效") from error
        if length < 0 or length > MAX_BODY_BYTES:
            raise ToolError("请求体过大", 413)
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ToolError("请求体必须是 JSON 对象") from error
        if payload is None:
            return {}
        if not isinstance(payload, dict):
            raise ToolError("请求体必须是 JSON 对象")
        return payload

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


class LoopbackServer:
    def __init__(self, *, host: str, port: int, token: str, tools: list[dict[str, Any]], dispatch: DispatchFn) -> None:
        self.host = host
        self.port = port
        self.token = token
        self._tools = tools
        self._dispatch = dispatch
        self._httpd: BridgeHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> int:
        last_error: OSError | None = None
        for port in range(self.port, self.port + 10):
            try:
                httpd = BridgeHTTPServer(
                    (self.host or DEFAULT_HOST, port),
                    self.token,
                    self._tools,
                    self._dispatch,
                )
            except OSError as error:
                last_error = error
                continue
            self._httpd = httpd
            self.port = httpd.server_address[1]
            self._thread = threading.Thread(target=httpd.serve_forever, name="secagent-bridge-http", daemon=True)
            self._thread.start()
            return self.port
        raise RuntimeError(f"无法在 {self.host}:{self.port} 附近绑定端口：{last_error}")

    def stop(self) -> None:
        httpd = self._httpd
        thread = self._thread
        self._httpd = None
        self._thread = None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        if thread is not None:
            thread.join(timeout=2)

    def update_token(self, token: str) -> None:
        self.token = token
        if self._httpd is not None:
            self._httpd.bridge_token = token
