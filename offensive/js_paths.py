"""Extrator de caminhos candidatos a partir de texto (arquivos JS, HTML, JSON).
Puro: nenhuma chamada de rede. Usado pelo recon para descobrir rotas em bundles."""

from __future__ import annotations

import re

_PATH_RE = re.compile(
    r"""["'`]/([A-Za-z0-9_\-./%~]{2,120})["'`]"""
)
_CALL_RE = re.compile(
    r"""(?:fetch|axios(?:\.(?:get|post|put|patch|delete))?|open|\.(?:get|post|put|delete))\(\s*["'`]([^"'`]{2,160})["'`]"""
)
_VALID = re.compile(r"^[A-Za-z0-9_\-./%]+$")

def extract(text: str, limit: int = 500) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for regex in (_CALL_RE, _PATH_RE):
        for match in regex.finditer(text or ""):
            cand = match.group(1).strip()
            if not cand or cand.startswith("//") or cand.startswith("#"):
                continue
            if not _VALID.match(cand) or ".." in cand:
                continue
            path = "/" + cand.lstrip("/")
            if path not in seen:
                seen.add(path)
                out.append(path)
                if len(out) >= limit:
                    return out
    return out
