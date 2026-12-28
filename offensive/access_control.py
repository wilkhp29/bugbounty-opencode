"""Controle de acesso a objetos (BOLA/IDOR) comparando dois primários distintos.

A prova usa dois cabeçalhos de autenticação diferentes lidos do ambiente (nunca
de argv). O oráculo é: A e B recebem 200 com o mesmo objeto não vazio; o controle
é que a rota não seja pública (anônimo 401/403) e que a repetição confirme.
"""
from __future__ import annotations

import os
import re
from typing import Any

from .http import Target, auth_headers
from .store import Store
from .taxonomy import CAPABILITIES, SEVERITY

OBJECT_PATH_RE = re.compile(r"/\d+$")


def _header_from_env(name: str) -> dict[str, str]:
    """Lê um cabeçalho completo ('Nome: valor') de uma variável de ambiente."""
    return auth_headers("header", name)


def compare_bola(
    store: Store, target: Target, path: str, headers_a: dict[str, str], headers_b: dict[str, str]
) -> list[str]:
    a1 = target.get(path, headers=headers_a, note="access-control bola A")
    b1 = target.get(path, headers=headers_b, note="access-control bola B")
    if not (a1.status == 200 and b1.status == 200 and a1.body and a1.body == b1.body):
        store.add_evidence(
            "bola_negative",
            f"BOLA em {path}: respostas divergentes (A HTTP {a1.status}, B HTTP {b1.status})",
            {"path": path, "status_a": a1.status, "status_b": b1.status},
        )
        return []
    anon = target.get(path, note="access-control bola anon control")
    if anon.status == 200:
        store.add_evidence(
            "bola_unresolved",
            f"BOLA em {path}: objeto já é público (anônimo HTTP 200); comparação de primários é inconclusiva",
            {"path": path, "anon_status": anon.status},
        )
        return []
    a2 = target.get(path, headers=headers_a, note="access-control bola A rerun")
    b2 = target.get(path, headers=headers_b, note="access-control bola B rerun")
    if not (a2.status == 200 and b2.status == 200 and a1.body == a2.body == b1.body == b2.body):
        store.add_evidence(
            "bola_unresolved",
            f"BOLA em {path}: igualdade não se repetiu na reexecução",
            {"path": path, "a2": a2.status, "b2": b2.status},
        )
        return []
    evidence_id = store.add_evidence(
        "bola",
        f"dois primários distintos leem o mesmo objeto em {path} (A e B HTTP 200, corpo idêntico, anônimo {anon.status})",
        {"path": path, "anon_status": anon.status, "identical_body": True, "bytes": len(a1.body)},
    )
    title = f"BOLA: dois primários distintos leem o mesmo objeto em {path}"
    summary = (
        f"GET {path}: primário A e primário B obtêm HTTP 200 com o mesmo objeto ({len(a1.body)} bytes); "
        f"anônimo recebe HTTP {anon.status}; reexecução idêntica. Autorização por objeto ausente."
    )
    finding_id = store.add_finding(
        "bola", title, SEVERITY["bola"], "GET", path, evidence_id, summary, CAPABILITIES["bola"]
    )
    candidate_id = store.add_candidate(
        "bola", title, "GET", path, evidence_id,
        "A e B recebem 200 com corpo idêntico; anônimo negado",
        "anônimo sem acesso ao mesmo caminho", {"path": path}, status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]


def auto(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    """Usa DANY_AUTH_A/DANY_AUTH_B (cabeçalhos completos) para comparar o primeiro objeto numerado."""
    if not (os.environ.get("DANY_AUTH_A") and os.environ.get("DANY_AUTH_B")):
        return []
    try:
        headers_a = _header_from_env("DANY_AUTH_A")
        headers_b = _header_from_env("DANY_AUTH_B")
    except (KeyError, ValueError):
        return []
    for endpoint in recon.get("endpoints", []):
        if OBJECT_PATH_RE.search(endpoint.get("path", "")):
            return compare_bola(store, target, endpoint["path"], headers_a, headers_b)
    return []
