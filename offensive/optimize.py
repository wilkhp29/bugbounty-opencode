"""Otimização da eficácia operacional: priorização por valor esperado e métricas."""
from __future__ import annotations

from typing import Any

from .store import Store
from .taxonomy import SEVERITY_ORDER

# Probabilidade prévia de sucesso por classe (heurística operacional, não medida).
PRIOR: dict[str, float] = {
    "security_headers": 0.90,
    "exposed_file": 0.35,
    "cors": 0.30,
    "xss_reflection": 0.45,
    "sqli_error": 0.25,
    "open_redirect": 0.30,
    "path_traversal": 0.30,
    "user_enumeration": 0.50,
    "default_credentials": 0.20,
    "jwt_none": 0.25,
    "jwt_weak_secret": 0.20,
    "mass_assignment": 0.30,
    "cookie_flags": 0.50,
    "admin_path": 0.20,
    "ssrf": 0.25,
    "ssti": 0.20,
    "bola": 0.30,
    "race": 0.25,
    "waf_bypass": 0.30,
    "upload": 0.25,
    "cloud_bucket": 0.20,
    "ntlm_info": 0.40,
    "token_reuse": 0.30,
}
# Custo estimado em requisições para confirmar um candidato da classe.
COST: dict[str, int] = {
    "security_headers": 1,
    "exposed_file": 2,
    "cors": 3,
    "xss_reflection": 3,
    "sqli_error": 3,
    "open_redirect": 3,
    "path_traversal": 3,
    "user_enumeration": 2,
    "default_credentials": 7,
    "jwt_none": 3,
    "jwt_weak_secret": 3,
    "mass_assignment": 3,
    "cookie_flags": 1,
    "admin_path": 2,
    "ssrf": 3,
    "ssti": 3,
    "bola": 4,
    "race": 10,
    "waf_bypass": 3,
    "upload": 5,
    "cloud_bucket": 2,
    "ntlm_info": 2,
    "token_reuse": 4,
}
SEVERITY_WEIGHT = {"critical": 4.0, "high": 3.0, "medium": 2.0, "low": 1.0, "info": 0.5}


def expected_value(klass: str, severity: str | None = None) -> float:
    """Valor esperado = impacto × prioridade / custo (requisições)."""
    if severity is None:
        from .taxonomy import SEVERITY

        severity = SEVERITY.get(klass, "low")
    impact = SEVERITY_WEIGHT.get(severity.lower(), 1.0)
    prior = PRIOR.get(klass, 0.25)
    cost = max(1, COST.get(klass, 3))
    return round(impact * prior / cost, 4)


def rank(store: Store, budget: int | None = None) -> dict[str, Any]:
    """Ordena candidatos por valor esperado e aloca um orçamento de requisições."""
    pending = store.list_candidates(status="candidate")
    scored = []
    for cand in pending:
        klass = cand["klass"]
        score = expected_value(klass)
        scored.append({
            "candidate": cand["id"],
            "klass": klass,
            "path": cand["path"],
            "score": score,
            "cost": COST.get(klass, 3),
        })
    scored.sort(key=lambda item: (-item["score"], item["candidate"]))
    remaining = budget if budget is not None else store.budget_left()
    plan, spent = [], 0
    for item in scored:
        if spent + item["cost"] <= remaining:
            plan.append(item)
            spent += item["cost"]
    return {"budget": remaining, "planned_cost": spent, "plan": plan}


def metrics(store: Store) -> dict[str, Any]:
    requests = store.list_requests()
    findings = store.list_findings()
    candidates = store.list_candidates()
    confirmed = [c for c in candidates if c["status"] == "confirmed"]
    confirmed_candidates = len(confirmed)
    hit_rate = round(confirmed_candidates / len(candidates), 4) if candidates else None
    per_finding = round(len(requests) / len(findings), 2) if findings else None
    by_class: dict[str, int] = {}
    for finding in findings:
        by_class[finding["klass"]] = by_class.get(finding["klass"], 0) + 1
    status_counts: dict[str, int] = {}
    for cand in candidates:
        status_counts[cand["status"]] = status_counts.get(cand["status"], 0) + 1
    return {
        "requests": len(requests),
        "budget": store.scope.max_requests,
        "candidates": len(candidates),
        "candidate_status": status_counts,
        "findings": len(findings),
        "findings_by_class": by_class,
        "chains": len(store.list_chains()),
        "candidate_confirmation_rate": hit_rate,
        "requests_per_finding": per_finding,
        "severity_counts": _severity_counts(findings),
    }


def _severity_counts(findings: list[dict[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for finding in findings:
        out[finding["severity"]] = out.get(finding["severity"], 0) + 1
    return out
