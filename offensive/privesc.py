"""Escalação de privilégios: mass assignment no registro e acesso a rota administrativa."""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from .http import Target
from .store import Store
from .taxonomy import CAPABILITIES, SEVERITY

REGISTER_PATH_RE = re.compile(r"(regist|signup|sign-up|/users?$|/account)", re.I)
ROLE_RE = re.compile(r"""["']?role["']?\s*[:=]\s*["']?admin""", re.I)


def _response_role(resp) -> str | None:
    """Extrai 'role' de um corpo JSON (ou None)."""
    try:
        data = json.loads(resp.text)
    except Exception:
        return None
    if isinstance(data, dict):
        value = data.get("role")
        if isinstance(value, str):
            return value
        user = data.get("user")
        if isinstance(user, dict) and isinstance(user.get("role"), str):
            return user["role"]
    return None


def _payload(suffix: str, privileged: bool) -> bytes:
    data: dict[str, Any] = {
        "username": f"dany-{suffix}",
        "email": f"dany-{suffix}@dany.invalid",
        "password": "Dany-Test-Pass-1",
    }
    if privileged:
        data["role"] = "admin"
        data["is_admin"] = True
    return json.dumps(data).encode("utf-8")


def probe_mass_assignment(store: Store, target: Target, path: str) -> list[str]:
    """Compara registro normal com registro contendo role=admin; verifica o papel armazenado."""
    suffix = uuid.uuid4().hex[:10]
    control = target.post(path, body=_payload(suffix, False), note="privesc mass-assign control")
    if control.status >= 400 or control.status == 0:
        store.add_evidence(
            "mass_assignment_unresolved",
            f"registro de controle em {path} falhou (HTTP {control.status})",
            {"path": path, "status": control.status},
        )
        return []
    probe = target.post(path, body=_payload(suffix, True), note="privesc mass-assign probe")
    if probe.status >= 400 or probe.status == 0:
        store.add_evidence(
            "mass_assignment_unresolved",
            f"sonda com role em {path} falhou (HTTP {probe.status})",
            {"path": path, "status": probe.status},
        )
        return []
    control_role = _response_role(control)
    probe_role = _response_role(probe)
    stored_admin = (probe_role or "").lower() == "admin" or (
        probe_role is None and bool(ROLE_RE.search(probe.text))
    )
    control_admin = (control_role or "").lower() == "admin"
    if not stored_admin or control_admin:
        store.add_evidence(
            "mass_assignment_negative",
            f"mass assignment em {path}: controle role={control_role!r}, sonda role={probe_role!r}",
            {"path": path, "control_role": control_role, "probe_role": probe_role},
        )
        return []
    # Reexecução com novo sufixo para provar reprodutibilidade.
    suffix2 = uuid.uuid4().hex[:10]
    rerun = target.post(path, body=_payload(suffix2, True), note="privesc mass-assign rerun")
    rerun_role = _response_role(rerun)
    rerun_admin = rerun.status < 400 and (
        (rerun_role or "").lower() == "admin" or (rerun_role is None and bool(ROLE_RE.search(rerun.text)))
    )
    if not rerun_admin:
        store.add_evidence(
            "mass_assignment_unresolved",
            f"mass assignment em {path} não repetiu (HTTP {rerun.status})",
            {"path": path, "rerun_status": rerun.status},
        )
        return []
    evidence_id = store.add_evidence(
        "mass_assignment",
        f"campo role aceito e armazenado em {path}: controle role={control_role!r}, sonda role={probe_role!r}",
        {
            "path": path,
            "control_status": control.status,
            "probe_status": probe.status,
            "control_role": control_role,
            "probe_role": probe_role,
            "stored_role_confirmed": True,
            "downstream_privilege_verified": False,
        },
    )
    title = f"Mass assignment de role em {path}"
    summary = (
        f"POST {path}: registro de controle armazenou role={control_role!r}; registro com role=admin "
        f"armazenou role={probe_role!r} (HTTP {probe.status}); reexecução confirmou. "
        f"Papel armazenado verificado; impacto privilegiado a jusante não verificado."
    )
    finding_id = store.add_finding(
        "mass_assignment", title, SEVERITY["mass_assignment"], "POST", path, evidence_id, summary,
        CAPABILITIES["mass_assignment"],
    )
    candidate_id = store.add_candidate(
        "mass_assignment", title, "POST", path, evidence_id,
        "sonda com role=admin armazenou admin; controle armazenou papel padrão",
        "registro sem campos privilegiados",
        {"path": path, "stored_role_confirmed": True, "downstream_privilege_verified": False},
        status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]


def probe_admin_path(
    store: Store, target: Target, path: str = "/admin", *, marker: str | None = None
) -> list[str]:
    """Acesso anônimo a uma rota administrativa (forced browsing) — hipótese simples."""
    resp = target.get(path, note="privesc admin path")
    text_lower = resp.text.lower()
    looks_admin = resp.status == 200 and (marker.lower() in text_lower if marker else "admin" in text_lower)
    if not looks_admin:
        store.add_evidence(
            "admin_path_negative", f"rota administrativa {path} não acessível anonimamente (HTTP {resp.status})",
            {"path": path, "status": resp.status},
        )
        return []
    evidence_id = store.add_evidence(
        "admin_path", f"rota administrativa {path} acessível sem autenticação (HTTP {resp.status})",
        {"path": path, "status": resp.status},
    )
    finding_id = store.add_finding(
        "admin_path", f"Acesso administrativo sem autenticação em {path}", SEVERITY["admin_path"],
        "GET", path, evidence_id, f"GET {path} anônimo retornou HTTP 200 com conteúdo administrativo.",
        CAPABILITIES["admin_path"],
    )
    candidate_id = store.add_candidate(
        "admin_path", f"Rota administrativa exposta em {path}", "GET", path, evidence_id,
        "HTTP 200 anônimo", "rota equivalente exigindo autenticação", {"path": path}, status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]


def auto(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    if not store.scope.mutation:
        return []
    for endpoint in recon.get("endpoints", []):
        path = endpoint.get("path", "")
        if not endpoint.get("params") and REGISTER_PATH_RE.search(path):
            return probe_mass_assignment(store, target, path)
    return []
