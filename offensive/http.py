"""Cliente HTTP com escopo estrito de origem, limite de corpo e contador no despacho."""
from __future__ import annotations

import http.client
import ssl
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urljoin

from .store import Store, utc_now

USER_AGENT = "Dany-Offensive/0.1 (+scope-bound)"


class BudgetExceeded(RuntimeError):
    """O orçamento de requisições da campanha acabou."""


class OutOfScope(ValueError):
    """O destino não pertence à origem autorizada."""


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    set_cookies: list[str]
    body: bytes
    elapsed_ms: int
    url: str
    error: str | None = None

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").lower()

    def header(self, name: str, default: str = "") -> str:
        return self.headers.get(name.lower(), default)

    @property
    def is_redirect(self) -> bool:
        return self.status in (301, 302, 303, 307, 308) and bool(self.headers.get("location"))


def _origin_tuple(origin: str) -> tuple[str, str, int]:
    parts = urlsplit(origin)
    scheme = parts.scheme
    return scheme, parts.hostname or "", parts.port or (443 if scheme == "https" else 80)


@dataclass
class Target:
    store: Store
    timeout: float = 5.0
    max_body: int = 262144
    user_agent: str = USER_AGENT
    _allowed: list[tuple[str, str, int]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._allowed = [_origin_tuple(item) for item in self.store.scope.origins]

    @property
    def allowed_origins(self) -> list[tuple[str, str, int]]:
        return list(self._allowed)

    # ----- validação de escopo (origem principal + origens extras declaradas) -----
    def resolve(self, path_or_url: str) -> tuple[tuple[str, str, int], str]:
        """Devolve ((scheme, host, port), request_target) para um caminho ou URL."""
        raw = path_or_url.strip()
        if raw.startswith(("http://", "https://")):
            parts = urlsplit(raw)
            if parts.username or parts.password:
                raise OutOfScope("URL com credenciais embutidas")
            tup = (
                parts.scheme,
                parts.hostname or "",
                parts.port or (443 if parts.scheme == "https" else 80),
            )
            if tup not in self._allowed:
                raise OutOfScope(f"fora da origem autorizada: {raw}")
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query
            return tup, target
        if not raw.startswith("/") or raw.startswith("//"):
            raise OutOfScope("caminho deve começar com uma única '/'")
        if any(ch in raw for ch in ("\r", "\n")):
            raise OutOfScope("caminho com CR/LF")
        return self._allowed[0], raw

    # ----- despacho -----
    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | str | None = None,
        content_type: str | None = None,
        note: str = "",
        follow: bool | None = None,
    ) -> Response:
        if self.store.request_count() >= self.store.scope.max_requests:
            raise BudgetExceeded("orçamento de requisições da campanha esgotado")
        follow = self.store.scope.allow_redirects if follow is None else follow
        response = self._send(method.upper(), path, headers=headers, body=body, content_type=content_type, note=note)
        hops = 0
        while follow and response.is_redirect and hops < 3:
            location = response.headers.get("location", "")
            if not location:
                break
            next_url = urljoin(path if path.startswith("http") else self.store.scope.origin + path, location)
            try:
                self.resolve(next_url)
            except OutOfScope:
                break  # redirecionamento externo não é seguido
            path = next_url
            response = self._send("GET", path, headers=headers, body=None, content_type=None, note=note + " (redirect)")
            hops += 1
        return response

    def get(self, path: str, **kwargs) -> Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, body: bytes | str = b"", content_type: str = "application/json", **kwargs) -> Response:
        return self.request("POST", path, body=body, content_type=content_type, **kwargs)

    def _send(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | str | None = None,
        content_type: str | None = None,
        note: str = "",
    ) -> Response:
        if self.store.request_count() >= self.store.scope.max_requests:
            raise BudgetExceeded("orçamento de requisições da campanha esgotado")
        (scheme, host, port), target = self.resolve(path)
        netloc = f"{host}:{port}"
        send_headers = {"User-Agent": self.user_agent, "Accept": "*/*"}
        if headers:
            send_headers.update(headers)
        if content_type:
            send_headers["Content-Type"] = content_type
        if isinstance(body, str):
            body = body.encode("utf-8")
        if body is not None:
            send_headers["Content-Length"] = str(len(body))
        started = time.monotonic()
        elapsed_ms = 0
        status = 0
        resp_headers: dict[str, str] = {}
        set_cookies: list[str] = []
        data = b""
        error: str | None = None
        url = f"{scheme}://{netloc}{target}"
        conn = None
        try:
            if scheme == "https":
                conn = http.client.HTTPSConnection(host, port, timeout=self.timeout, context=ssl.create_default_context())
            else:
                conn = http.client.HTTPConnection(host, port, timeout=self.timeout)
            conn.request(method, target, body=body, headers=send_headers)
            raw = conn.getresponse()
            status = int(raw.status)
            for name, value in raw.getheaders():
                key = name.lower()
                if key == "set-cookie":
                    set_cookies.append(value)
                    continue
                if key not in resp_headers:
                    resp_headers[key] = value
                else:
                    resp_headers[key] = resp_headers[key] + ", " + value
            data = raw.read(self.max_body)
        except Exception as exc:  # rede/parse: registra status 0 e devolve erro curto
            error = type(exc).__name__ + ": " + str(exc)[:120]
        finally:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
        self.store.record_request(method, target, status, len(data), elapsed_ms, note)
        return Response(
            status=status,
            headers=resp_headers,
            set_cookies=set_cookies,
            body=data,
            elapsed_ms=elapsed_ms,
            url=url,
            error=error,
        )


def auth_headers(scheme: str, env_var: str) -> dict[str, str]:
    """Monta cabeçalho de autenticação lendo o segredo apenas do ambiente."""
    import os

    value = os.environ.get(env_var, "")
    if not value:
        raise KeyError(f"variável de ambiente ausente: {env_var}")
    scheme = scheme.lower()
    if scheme == "bearer":
        return {"Authorization": f"Bearer {value}"}
    if scheme == "cookie":
        return {"Cookie": value}
    if scheme == "header":
        # Formato: Nome: valor
        if ":" not in value:
            raise ValueError("valor de header deve ser 'Nome: valor'")
        name, val = value.split(":", 1)
        return {name.strip(): val.strip()}
    raise ValueError("esquema de autenticação deve ser bearer, cookie ou header")


def now_utc() -> str:
    return utc_now()
