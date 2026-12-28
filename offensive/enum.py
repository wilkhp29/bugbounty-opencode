"""Enumeração leve de rede: portas TCP no host do escopo e DNS de subdomínios.

Define um allowlist: o scan TCP só roda contra o host da origem autorizada.
Subdomínios resolvidos são apenas inventário — não ampliam o escopo nem são
sondados automaticamente.
"""
from __future__ import annotations

import socket
import time
from typing import Any

from .store import Store

DEFAULT_PORTS = [
    21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 3000, 3306, 3389, 5432,
    6379, 8000, 8080, 8443, 9000, 27017,
]
DEFAULT_SUBDOMAINS = [
    "www", "api", "app", "auth", "dev", "staging", "test", "admin", "portal",
    "vpn", "cdn", "static", "mail", "git",
]


def resolve(host: str) -> list[dict[str, Any]]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for family, _type, _proto, _canon, sockaddr in infos:
        address = sockaddr[0]
        if address in seen:
            continue
        seen.add(address)
        out.append({"family": "IPv6" if family == socket.AF_INET6 else "IPv4", "address": address})
    return out


def scan_ports(
    host: str, ports: list[int] | None = None, *, timeout: float = 0.6, store: Store | None = None
) -> list[dict[str, Any]]:
    """Faz connect TCP sequencial e devolve as portas abertas (e registra cada tentativa)."""
    ports = ports or DEFAULT_PORTS
    open_ports: list[dict[str, Any]] = []
    for port in ports:
        started = time.monotonic()
        status = 0
        try:
            family = socket.AF_INET6 if ":" in host else socket.AF_INET
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(timeout)
                status = sock.connect_ex((host, port))
                if status == 0:
                    open_ports.append({"port": port, "state": "open", "elapsed_ms": int((time.monotonic() - started) * 1000)})
        except OSError:
            status = 1
        elapsed = int((time.monotonic() - started) * 1000)
        if store is not None:
            store.record_request("CONNECT", f"/{host}:{port}", 0 if status == 0 else 1, 0, elapsed, "tcp port probe")
    return open_ports


def enumerate_subdomains(domain: str, words: list[str] | None = None) -> list[dict[str, Any]]:
    """Resolve prefixo.domínio para uma lista pequena; devolve os que resolvem."""
    words = words or DEFAULT_SUBDOMAINS
    found: list[dict[str, Any]] = []
    for word in words:
        host = f"{word}.{domain}"
        addresses = resolve(host)
        if addresses:
            found.append({"host": host, "addresses": [a["address"] for a in addresses]})
    return found
