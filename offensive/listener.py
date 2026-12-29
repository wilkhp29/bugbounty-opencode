"""Servidor HTTP de loopback para callbacks (confirmação OOB em laboratório local).
Escuta apenas em 127.0.0.1 e registra hits em memória."""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.hits.append({"method": "GET", "path": self.path, "t": time.time()})
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")
    do_POST = do_GET
    def log_message(self, *a):  # silencioso
        pass

class Listener:
    def __init__(self, port: int = 0):
        self.server = HTTPServer(("127.0.0.1", port), _Handler)
        self.server.hits: list[dict] = []
        self.server.allow_reuse_address = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
    @property
    def port(self) -> int:
        return self.server.server_address[1]
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/cb"
    def get_hits(self) -> list[dict]:
        return list(self.server.hits)
    def wait_for_hit(self, timeout_s: float = 10.0) -> dict | None:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self.server.hits:
                return self.server.hits[-1]
            time.sleep(0.1)
        return None
    def encerrar(self) -> None:
        self.server.shutdown()
        self.server.server_close()
