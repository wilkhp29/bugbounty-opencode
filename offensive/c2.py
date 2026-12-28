"""Coletor de callbacks HTTP local (loopback) para provas OOB e C2 mínimo.

Endpoints: qualquer GET/POST registra um hit; GET /task retira uma tarefa da fila.
"""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _handle(self) -> None:
        server = self.server
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length else b""
        with server.lock:
            if parts.path == "/task":
                task = server.tasks.pop(0) if server.tasks else ""
                payload: dict[str, Any] = {"task": task}
            else:
                server.hits.append({
                    "method": self.command,
                    "path": parts.path[:200],
                    "query": {key: value[:1] for key, value in query.items()},
                    "bytes": len(body),
                })
                payload = {"ok": True}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = _handle
    do_POST = _handle


class CallbackServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self.httpd = ThreadingHTTPServer((host, port), _Handler)
        self.httpd.daemon_threads = True
        self.httpd.hits = []  # type: ignore[attr-defined]
        self.httpd.tasks = []  # type: ignore[attr-defined]
        self.httpd.lock = threading.Lock()  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}"

    @property
    def hits(self) -> list[dict[str, Any]]:
        with self.httpd.lock:  # type: ignore[attr-defined]
            return list(self.httpd.hits)  # type: ignore[attr-defined]

    def enqueue(self, task: str) -> None:
        with self.httpd.lock:  # type: ignore[attr-defined]
            self.httpd.tasks.append(task)  # type: ignore[attr-defined]

    def start(self) -> "CallbackServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    def wait(self, timeout: float = 10.0, count: int = 1) -> list[dict[str, Any]]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            hits = self.hits
            if len(hits) >= count:
                return hits
            time.sleep(0.05)
        return self.hits
