"""Movimento lateral: o mesmo token/sessão é aceito em mais de uma origem do escopo."""
from __future__ import annotations

from typing import Any

from .http import Target
from .store import Store
from .taxonomy import CAPABILITIES, SEVERITY


def probe_token_reuse(store: Store, target: Target, path: str, headers: dict[str, str]) -> list[str]:
    origins = store.scope.origins
    if len(origins) < 2:
        store.add_evidence(
            "token_reuse_negative",
            "movimento lateral exige ao menos duas origens no escopo (--extra-origin)",
            {"origins": origins},
        )
        return []
    first: list[tuple[str, int]] = []
    for origin in origins:
        resp = target.get(origin.rstrip("/") + path, headers=headers, note="lateral token reuse")
        first.append((origin, resp.status))
    accepted = [origin for origin, status in first if status == 200]
    if len(accepted) < 2:
        store.add_evidence(
            "token_reuse_negative",
            f"token não foi aceito em duas origens ({[(o, s) for o, s in first]})",
            {"statuses": first},
        )
        return []
    again: list[tuple[str, int]] = []
    for origin in accepted:
        resp = target.get(origin.rstrip("/") + path, headers=headers, note="lateral token reuse rerun")
        again.append((origin, resp.status))
    if not all(status == 200 for _origin, status in again):
        return []
    evidence_id = store.add_evidence(
        "token_reuse",
        f"mesmo token aceito em {len(accepted)} origens: {', '.join(accepted)}",
        {"path": path, "origins": accepted},
    )
    title = f"Token de sessão aceito em {len(accepted)} origens do escopo"
    summary = f"GET {path}: o mesmo cabeçalho de autenticação recebeu HTTP 200 em {', '.join(accepted)} (repetido)."
    finding_id = store.add_finding(
        "token_reuse", title, SEVERITY["token_reuse"], "GET", path, evidence_id, summary,
        CAPABILITIES["token_reuse"],
    )
    candidate_id = store.add_candidate(
        "token_reuse", title, "GET", path, evidence_id,
        f"HTTP 200 em {len(accepted)} origens com o mesmo token",
        "origem que rejeita o token", {"path": path, "origins": accepted}, status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]
