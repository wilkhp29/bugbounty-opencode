"""Agente autônomo ofensivo: orquestra recon → descoberta → auth/sessão/privesc → exploração → cadeias.

O laço é determinístico e limitado pelo orçamento de requisições. Cada etapa é
registrada como evidência; falhas de orçamento encerram o laço como parcial.
"""
from __future__ import annotations

from typing import Any

from . import access_control, auth, chain, discovery, exploit, privesc, race, recon, session
from .http import BudgetExceeded, Target
from .store import Store

STEPS = ("recon", "discovery", "auth", "session", "privesc", "race", "access_control", "exploit", "chain")


def _counts(store: Store) -> dict[str, int]:
    return {
        "candidates": len(store.list_candidates()),
        "findings": len(store.list_findings()),
        "chains": len(store.list_chains()),
        "requests": store.request_count(),
    }


def run(store: Store, target: Target) -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    partial = False

    def step(name: str, fn):
        nonlocal partial
        before = _counts(store)
        try:
            fn()
        except BudgetExceeded:
            partial = True
            steps.append({"step": name, "status": "budget_exhausted", "before": before, "after": _counts(store)})
            return False
        after = _counts(store)
        steps.append({"step": name, "status": "ok", "before": before, "after": after})
        return True

    recon_data: dict[str, Any] = {}

    def do_recon():
        recon_data.update(recon.run(store, target))

    if not step("recon", do_recon):
        result = {"complete": False, "partial": True, "steps": steps, "counts": _counts(store)}
        store.add_evidence("agent_run", "agente encerrado por orçamento após recon", result)
        return result

    if not step("discovery", lambda: discovery.run(store, target)):
        pass

    # auth/session/privesc dependem de sinais do recon
    if not step("auth", lambda: auth.auto(store, target, recon_data)):
        pass
    if not step("session", lambda: session.auto(store, target, recon_data)):
        pass
    if not step("privesc", lambda: privesc.auto(store, target, recon_data)):
        pass
    if not step("race", lambda: race.auto(store, target, recon_data)):
        pass
    if not step("access_control", lambda: access_control.auto(store, target, recon_data)):
        pass
    step("exploit", lambda: exploit.confirm_all(store, target))
    step("chain", lambda: chain.build(store))

    result = {"complete": not partial, "partial": partial, "steps": steps, "counts": _counts(store)}
    store.add_evidence(
        "agent_run",
        f"agente: {result['counts']['findings']} achados, {result['counts']['chains']} cadeias, "
        f"{result['counts']['requests']} requisições" + (" (parcial)" if partial else ""),
        result,
    )
    return result
