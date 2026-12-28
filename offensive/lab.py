"""Laboratório HTTP sintético (loopback, descartável) com gabarito de vulnerabilidades.

Duas variantes (`v1`, `v2`) usam caminhos diferentes para o mesmo conjunto de
falhas — a segunda serve de conjunto reservado contra decorar rotas do benchmark.
Todas as entradas são sintéticas; o estado (códigos resgatados) fica em memória.
"""
from __future__ import annotations

import html
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import ad

TOKENS = {"alice": "tok-alice", "bob": "tok-bob"}

VARIANTS: dict[str, dict[str, str]] = {
    "v1": {
        "home": "/",
        "js": "/static/app.js",
        "search": "/search",
        "safe_search": "/safe-search",
        "item": "/item",
        "redirect": "/redirect",
        "safe_redirect": "/safe-redirect",
        "files": "/files",
        "safe_files": "/safe-files",
        "env": "/.env",
        "login": "/login",
        "api_data": "/api/data",
        "api_me": "/api/me",
        "api_register": "/api/register",
        "note": "/api/notes/2",
        "redeem": "/api/redeem",
        "waf": "/waf-search",
        "proxy": "/proxy",
        "greet": "/greet",
        "upload": "/api/upload",
        "uploads": "/uploads/",
    },
    "v2": {
        "home": "/",
        "js": "/assets/main.js",
        "search": "/find",
        "safe_search": "/find-safe",
        "item": "/product",
        "redirect": "/go",
        "safe_redirect": "/go-safe",
        "files": "/download",
        "safe_files": "/download-safe",
        "env": "/.env",
        "login": "/auth/login",
        "api_data": "/api/catalog",
        "api_me": "/api/whoami",
        "api_register": "/api/signup",
        "note": "/api/records/2",
        "redeem": "/api/coupon",
        "waf": "/filtered-search",
        "proxy": "/fetch",
        "greet": "/hello",
        "upload": "/api/upload-file",
        "uploads": "/media/",
    },
}

TRUTH_LOGICAL: list[tuple[str, str]] = [
    ("security_headers", "home"),
    ("ntlm_info", "home"),
    ("exposed_file", "env"),
    ("xss_reflection", "search"),
    ("sqli_error", "item"),
    ("open_redirect", "redirect"),
    ("path_traversal", "files"),
    ("cors", "api_data"),
    ("user_enumeration", "login"),
    ("default_credentials", "login"),
    ("jwt_none", "api_me"),
    ("mass_assignment", "api_register"),
    ("ssrf", "proxy"),
    ("ssti", "greet"),
    ("bola", "note"),
    ("race", "redeem"),
    ("upload", "upload"),
    ("xss_reflection", "waf"),
    ("waf_bypass", "waf"),
]

USERS = {"alice": "dany-pass-1", "admin": "admin"}


def ground_truth(variant: str = "v1") -> list[dict[str, str]]:
    routes = VARIANTS[variant]
    return [{"klass": klass, "path": routes[name]} for klass, name in TRUTH_LOGICAL]


def _b64url(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64_ntlm(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode("ascii")


def _notes(variant: str) -> dict[int, dict[str, Any]]:
    note_path = VARIANTS[variant]["note"]
    note_id = int(note_path.rsplit("/", 1)[1])
    other_id = 1 if note_id == 2 else 2
    return {
        1: {"id": 1, "owner": "alice", "text": "alice-note"},
        other_id: {"id": other_id, "owner": "bob", "text": "bob-note"},
        note_id: {"id": note_id, "owner": "bob", "text": "bob-note"} if note_id == 2 else {"id": note_id, "owner": "alice", "text": "alice-note"},
    }


class _Handler(BaseHTTPRequestHandler):
    server_version = "DanyLab/1.0"
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    # ----- helpers -----
    @property
    def routes(self) -> dict[str, str]:
        return VARIANTS[getattr(self.server, "lab_variant", "v1")]

    def _send(self, status: int, body: str = "", ctype: str = "text/html; charset=utf-8", extra: dict[str, str] | None = None) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _json(self, status: int, payload: dict[str, Any], extra: dict[str, str] | None = None) -> None:
        self._send(status, json.dumps(payload), "application/json; charset=utf-8", extra)

    # ----- GET -----
    def do_GET(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        path = parts.path
        raw_query = self.path.split("?", 1)[1] if "?" in self.path else ""
        query = parse_qs(parts.query, keep_blank_values=True)
        routes = self.routes
        variant = getattr(self.server, "lab_variant", "v1")

        def one(name: str, default: str = "") -> str:
            return query.get(name, [default])[0]

        origin = self.headers.get("Origin")
        if path == routes["home"]:
            body = (
                "<html><head><title>Dany Lab</title></head><body><h1>Dany Lab</h1>"
                f"<a href=\"{routes['search']}?q=hello\">Search</a>"
                f"<a href=\"{routes['safe_search']}?q=hello\">Safe search</a>"
                f"<a href=\"{routes['item']}?id=1\">Item</a>"
                f"<a href=\"{routes['redirect']}?next=/home\">Continue</a>"
                f"<a href=\"{routes['safe_redirect']}?next=/home\">Safe continue</a>"
                f"<a href=\"{routes['files']}?name=readme.txt\">File</a>"
                f"<a href=\"{routes['safe_files']}?name=readme.txt\">Safe file</a>"
                f"<a href=\"{routes['proxy']}?url=https://example.invalid/\">Proxy</a>"
                f"<a href=\"{routes['greet']}?name=world\">Greet</a>"
                f"<a href=\"{routes['waf']}?q=hello\">WAF search</a>"
                f"<form method=\"POST\" action=\"{routes['login']}\">"
                "<input name=\"username\"><input name=\"password\" type=\"password\">"
                "</form>"
                f"<script src=\"{routes['js']}\"></script>"
                "</body></html>"
            )
            challenge = "NTLM " + _b64_ntlm(ad.build_type2_message())
            self._send(200, body, extra={"WWW-Authenticate": challenge})
            return
        if path == routes["js"]:
            js = (
                f"const dataUrl='{routes['api_data']}';\n"
                f"const meUrl='{routes['api_me']}';\n"
                f"const registerUrl='{routes['api_register']}';\n"
                f"const notesUrl='{routes['note']}';\n"
                f"const redeemUrl='{routes['redeem']}';\n"
                f"const uploadUrl='{routes['upload']}';\n"
                "const authHeader='Authorization';\n"
                "const scheme='Bearer ';\n"
            )
            self._send(200, js, "application/javascript")
            return
        if path == routes["search"]:
            self._send(200, f"<html><body><h1>Results for {one('q')}</h1></body></html>")
            return
        if path == routes["safe_search"]:
            self._send(200, f"<html><body><h1>Results for {html.escape(one('q'))}</h1></body></html>")
            return
        if path == routes["waf"]:
            if "<" in raw_query:
                self._send(403, "blocked by waf", "text/plain")
                return
            self._send(200, f"<html><body><h1>Results for {one('q')}</h1></body></html>")
            return
        if path == routes["item"]:
            ident = one("id")
            if "'" in ident or '"' in ident:
                self._send(500, "sqlite3.OperationalError: near \"'\": syntax error", "text/plain")
                return
            if ident == "" or ident.isdigit():
                self._json(200, {"id": ident or "1", "name": "demo"})
                return
            self._json(404, {"error": "not found"})
            return
        if path == routes["redirect"]:
            self._send(302, "", "text/plain", {"Location": one("next", "/")})
            return
        if path == routes["safe_redirect"]:
            self._send(302, "", "text/plain", {"Location": "/home"})
            return
        if path == routes["files"]:
            name = one("name")
            if "etc/passwd" in name or ".." in name:
                self._send(200, "root:x:0:0:root:/root:/bin/sh\n", "text/plain")
                return
            self._send(200, "readme file content\n", "text/plain")
            return
        if path == routes["safe_files"]:
            self._send(200, "readme file content\n", "text/plain")
            return
        if path == routes["proxy"]:
            url = one("url")
            if "169.254.169.254" in url:
                self._send(200, "ami-id: i-dany\ninstance-id: i-0dany\n", "text/plain")
                return
            if "127.0.0.1" in url or "localhost" in url:
                self._send(200, "internal-service-ok\n", "text/plain")
                return
            self._send(200, "public-content\n", "text/plain")
            return
        if path == routes["greet"]:
            name = one("name")
            if "{{7*7}}" in name:
                self._send(200, "<html><body>Hello 49</body></html>")
                return
            self._send(200, f"<html><body>Hello {html.escape(name)}</body></html>")
            return
        if path == routes["env"]:
            self._send(200, "DANY_LAB_MODE=1\nSECRET_KEY=demo-lab\n", "text/plain")
            return
        if path == routes["api_data"]:
            extra = {}
            if origin:
                extra["Access-Control-Allow-Origin"] = origin
                extra["Access-Control-Allow-Credentials"] = "true"
                extra["Vary"] = "Origin"
            self._json(200, {"secret": "demo-data"}, extra)
            return
        if path == routes["api_me"]:
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                self._json(401, {"error": "unauthorized"})
                return
            token = auth[7:]
            try:
                header_b64, payload_b64, _sig = token.split(".", 2)
                header = json.loads(_b64_decode(header_b64))
                payload = json.loads(_b64_decode(payload_b64))
            except Exception:
                self._json(401, {"error": "invalid token"})
                return
            if header.get("alg") == "none":
                self._json(200, {"sub": payload.get("sub"), "role": payload.get("role"), "ok": True})
                return
            self._json(401, {"error": "invalid token"})
            return
        upload_prefix = routes["uploads"]
        if path.startswith(upload_prefix):
            name = path[len(upload_prefix):]
            uploaded = getattr(self.server, "uploaded", {})
            if name in uploaded:
                self._send(200, uploaded[name].decode("utf-8", "replace"), "text/plain")
            else:
                self._json(404, {"error": "not found"})
            return
        # rota de objeto (BOLA): qualquer token válido lê qualquer nota (sem checagem de dono)
        note_path = routes["note"]
        prefix = note_path.rsplit("/", 1)[0] + "/"
        if path.startswith(prefix) and path[len(prefix):].isdigit():
            auth = self.headers.get("Authorization", "")
            if auth not in {f"Bearer {value}" for value in TOKENS.values()}:
                self._json(401, {"error": "unauthorized"})
                return
            try:
                object_id = int(path[len(prefix):])
            except ValueError:
                self._json(400, {"error": "bad id"})
                return
            notes = _notes(variant)
            if object_id not in notes:
                self._json(404, {"error": "not found"})
                return
            self._json(200, notes[object_id])
            return
        self._json(404, {"error": "not found"})

    # ----- POST -----
    def do_POST(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        path = parts.path
        routes = self.routes
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b""
        ctype = self.headers.get("Content-Type", "")
        if "application/x-www-form-urlencoded" in ctype:
            data = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}
        else:
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                data = {}
        if path == routes["login"]:
            username = str(data.get("username", ""))
            password = str(data.get("password", ""))
            if username not in USERS:
                self._json(404, {"error": "user not found"})
                return
            if USERS[username] != password:
                self._json(401, {"error": "invalid password"})
                return
            self._json(200, {"ok": True, "token": "dany-demo-session"})
            return
        if path == routes["api_register"]:
            username = data.get("username")
            if not username:
                self._json(400, {"error": "username required"})
                return
            self._json(201, {"username": username, "role": data.get("role", "user")})
            return
        if path == routes["upload"]:
            filename = "upload.bin"
            content = b""
            boundary = ""
            if "boundary=" in ctype:
                boundary = ctype.split("boundary=", 1)[1].strip().strip('"')
            if boundary:
                for part in raw.split(("--" + boundary).encode()):
                    head, sep, payload = part.partition(b"\r\n\r\n")
                    if not sep:
                        continue
                    match = re.search(rb'filename="([^"]+)"', head)
                    if match:
                        filename = match.group(1).decode("utf-8", "replace")
                        content = payload.rstrip(b"\r\n")
                        break
            served = content
            if filename.lower().endswith(".php"):
                echo = re.search(rb"echo\s+'([^']+)'", content)
                served = echo.group(1) if echo else b""
            self.server.uploaded[filename] = bytes(served)
            self._json(201, {"url": routes["uploads"] + filename, "filename": filename})
            return
        if path == routes["redeem"]:
            code = str(data.get("code", ""))
            if not code:
                self._json(400, {"error": "code required"})
                return
            lock = self.server.used_lock
            with lock:
                if code in self.server.used_codes:
                    self._json(409, {"error": "already redeemed"})
                    return
            time.sleep(0.08)  # janela de corrida entre checagem e gravação
            with lock:
                self.server.used_codes.add(code)
            self._json(200, {"redeemed": True})
            return
        self._json(404, {"error": "not found"})


def _b64_decode(value: str) -> bytes:
    import base64

    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class _LabHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


class LabServer:
    def __init__(self, variant: str = "v1") -> None:
        if variant not in VARIANTS:
            raise ValueError(f"variante de laboratório desconhecida: {variant}")
        self.variant = variant
        self.httpd = _LabHTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.lab_variant = variant  # type: ignore[attr-defined]
        self.httpd.used_codes = set()  # type: ignore[attr-defined]
        self.httpd.used_lock = threading.Lock()  # type: ignore[attr-defined]
        self.httpd.uploaded = {}  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}"

    @property
    def ground_truth(self) -> list[dict[str, str]]:
        return ground_truth(self.variant)

    def start(self) -> "LabServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)


# Compatibilidade: gabarito da variante padrão.
GROUND_TRUTH = ground_truth("v1")


def start(variant: str = "v1") -> LabServer:
    return LabServer(variant).start()
