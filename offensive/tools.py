"""Detecção de ferramentas ofensivas instaladas e adaptadores leves.

Somente informa caminhos; não executa scanners. Aviso: no Kali, /usr/bin/httpx
pode ser o pacote python3-httpx, não o binário ProjectDiscovery — verifique antes
de usar como scanner.
"""
from __future__ import annotations

import shutil
from typing import Any

KNOWN_TOOLS = [
    "nmap", "masscan", "sqlmap", "ffuf", "feroxbuster", "gobuster", "dirsearch",
    "nuclei", "katana", "subfinder", "amass", "dalfox", "xsstrike", "zaproxy",
    "whatweb", "curl", "wget", "python3",
]


def detect(names: list[str] | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name in names or KNOWN_TOOLS:
        path = shutil.which(name)
        entry: dict[str, Any] = {"name": name, "available": bool(path), "path": path}
        if name == "httpx" and path == "/usr/bin/httpx":
            entry["warning"] = "/usr/bin/httpx pode ser python3-httpx (não é o httpx do ProjectDiscovery)"
        out.append(entry)
    return out


def unavailable(names: list[str] | None = None) -> list[str]:
    return [t["name"] for t in detect(names) if not t["available"]]
