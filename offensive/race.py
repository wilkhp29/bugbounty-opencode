"""Condição de corrida (TOCTOU) em operações de uso único.

Controle: o mesmo código é aceito uma vez e rejeitado na repetição (semântica de
uso único). Oráculo: com códigos novos enviados em paralelo, mais de um é aceito.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from typing import Callable

from .http import Target
from .store import Store
from .taxonomy import CAPABILITIES, SEVERITY

RACE_PATH_RE = re.compile(r"/(redeem|claim|coupon|gift|apply|promo)\b", re.I)


def _default_body(code: str) -> str:
    return json.dumps({"code": code})


def _ok(resp) -> bool:
    return 200 <= resp.status < 300


def probe_race(
    store: Store,
    target: Target,
    path: str,
    body_builder: Callable[[str], str] | None = None,
    concurrency: int = 6,
) -> list[str]:
    body_builder = body_builder or _default_body
    control_code = "dany-" + uuid.uuid4().hex[:12]
    first = target.post(path, body=body_builder(control_code), note="race control first")
    if not _ok(first):
        store.add_evidence(
            "race_negative",
            f"race em {path}: primeiro POST de controle falhou (HTTP {first.status})",
            {"path": path, "status": first.status},
        )
        return []
    reuse = target.post(path, body=body_builder(control_code), note="race control reuse")
    if _ok(reuse):
        store.add_evidence(
            "race_negative",
            f"race em {path}: o código é aceito mais de uma vez sequencialmente (não é uso único)",
            {"path": path, "status": reuse.status},
        )
        return []
    race_code = "dany-race-" + uuid.uuid4().hex[:12]
    barrier = threading.Barrier(concurrency)
    results: list[object] = [None] * concurrency

    def worker(index: int) -> None:
        try:
            barrier.wait(timeout=5)
            results[index] = target.post(path, body=body_builder(race_code), note="race probe")
        except Exception as exc:  # registra a falha da thread sem derrubar o teste
            results[index] = exc

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(concurrency)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    successes = sum(1 for r in results if hasattr(r, "status") and _ok(r))
    if successes <= 1:
        store.add_evidence(
            "race_negative",
            f"race em {path}: {successes} de {concurrency} requisições simultâneas aceitas",
            {"path": path, "concurrency": concurrency, "successes": successes},
        )
        return []
    evidence_id = store.add_evidence(
        "race",
        f"race em {path}: {successes}/{concurrency} códigos simultâneos aceitos; reuso sequencial rejeitado (HTTP {reuse.status})",
        {"path": path, "concurrency": concurrency, "successes": successes, "reuse_status": reuse.status},
    )
    title = f"Condição de corrida em {path} (uso único aceito {successes} vezes em paralelo)"
    summary = (
        f"POST {path}: controle sequencial aceita 1 vez (repetição HTTP {reuse.status}); "
        f"{successes} de {concurrency} envios simultâneos foram aceitos com o mesmo código."
    )
    finding_id = store.add_finding(
        "race", title, SEVERITY["race"], "POST", path, evidence_id, summary, CAPABILITIES["race"]
    )
    candidate_id = store.add_candidate(
        "race", title, "POST", path, evidence_id,
        f"{successes}/{concurrency} sucessos simultâneos vs 1 no controle sequencial",
        "repetição sequencial do mesmo código é rejeitada",
        {"path": path, "concurrency": concurrency}, status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]


def auto(store: Store, target: Target, recon: dict) -> list[str]:
    if not store.scope.mutation:
        return []
    for endpoint in recon.get("endpoints", []):
        if RACE_PATH_RE.search(endpoint.get("path", "")):
            return probe_race(store, target, endpoint["path"])
    return []
