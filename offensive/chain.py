"""Encadeamento automatizado de vulnerabilidades.

Cada achado confirmado concede capacidades (taxonomia compartilhada). As regras
abaixo combinam capacidades em cadeias de impacto e gravam o encadeamento no ledger.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from .store import Store
from .taxonomy import SEVERITY_ORDER

_XSS_PAYLOAD = "<script>dany7f3a</script>"

RULES: list[dict[str, Any]] = [
    {
        "id": "token_forgery",
        "requires": ["TokenMint"],
        "severity": "critical",
        "title": "Forja de token",
        "impact": "Um token de sessão pode ser fabricado para outra identidade (admin), levando a account takeover.",
    },
    {
        "id": "sqli_db_read",
        "requires": ["DbRead"],
        "severity": "critical",
        "title": "Leitura do banco",
        "impact": "O conteúdo do banco (credenciais, dados de usuários) é legível a partir da injeção confirmada.",
    },
    {
        "id": "xss_session_hijack",
        "requires": ["Session"],
        "severity": "high",
        "title": "Sequestro de sessão via XSS",
        "impact": "Script confirmado no contexto da vítima pode ler token de sessão e permitir account takeover.",
    },
    {
        "id": "path_traversal_file_read",
        "requires": ["FileRead"],
        "severity": "high",
        "title": "Leitura arbitrária de arquivos",
        "impact": "Arquivos do servidor (config, /etc/passwd, segredos) podem ser lidos pela travessia confirmada.",
    },
    {
        "id": "exposed_secret",
        "requires": ["SecretRead"],
        "severity": "high",
        "title": "Segredo exposto",
        "impact": "Arquivo exposto contém segredo/chave usável para acessar outros componentes.",
    },
    {
        "id": "cors_data_exfil",
        "requires": ["ReadObject"],
        "severity": "high",
        "title": "Exfiltração cross-origin",
        "impact": "Um site atacante lê dados autenticados da vítima via CORS com credenciais.",
    },
    {
        "id": "role_admin",
        "requires": ["Role"],
        "severity": "high",
        "title": "Papel administrativo",
        "impact": "O atacante obtém um papel privilegiado (admin) por armazenamento indevido ou credencial.",
    },
    {
        "id": "user_enum_stuffing",
        "requires": ["UserEnum"],
        "severity": "medium",
        "title": "Enumeração de usuários",
        "impact": "Usernames válidos alimentam credential stuffing / password spraying sem ruído.",
    },
    {
        "id": "ssrf_internal_access",
        "requires": ["SsrfInternal"],
        "severity": "high",
        "title": "Acesso interno via SSRF",
        "impact": "O servidor busca URLs internas/metadados em nome do atacante, expondo serviços internos.",
    },
    {
        "id": "ssti_code_exec",
        "requires": ["CodeExec"],
        "severity": "critical",
        "title": "Execução de código no servidor (SSTI/upload)",
        "impact": "Expressão de template ou upload executável confirmado permite executar código no servidor.",
    },
    {
        "id": "race_double_spend",
        "requires": ["Race"],
        "severity": "high",
        "title": "Condição de corrida em uso único",
        "impact": "A mesma operação de uso único é aceita várias vezes em paralelo (duplo resgate/duplo gasto).",
    },
    {
        "id": "chain_ssrf_metadata",
        "requires": ["SsrfInternal", "SecretRead"],
        "severity": "critical",
        "title": "SSRF + segredo exposto: credenciais de nuvem",
        "impact": "Metadados internos alcançados via SSRF combinam-se ao segredo exposto para acesso à nuvem.",
    },
    {
        "id": "open_redirect_oauth",
        "requires": ["Redirect"],
        "severity": "medium",
        "title": "Redirecionamento aberto",
        "impact": "Desvio de vítima para origem atacante; em fluxos OAuth pode vazar code/token.",
    },
    # Cadeias compostas (exigem duas capacidades de achados distintos).
    {
        "id": "chain_redirect_session",
        "requires": ["Redirect", "Session"],
        "severity": "critical",
        "title": "Redirecionamento aberto + sessão: roubo de token",
        "impact": "O redirecionamento aberto desvia o fluxo (ex.: OAuth) e a sessão confirmada permite capturar o token.",
    },
    {
        "id": "chain_db_role",
        "requires": ["DbRead", "Role"],
        "severity": "critical",
        "title": "Leitura do banco + papel administrativo: escalada persistente",
        "impact": "Credenciais extraídas do banco combinam-se ao papel elevado para persistência administrativa.",
    },
    {
        "id": "chain_secret_role",
        "requires": ["SecretRead", "Role"],
        "severity": "critical",
        "title": "Segredo exposto + papel: takeover administrativo",
        "impact": "Segredo vazado permite assumir a identidade privilegiada confirmada.",
    },
    {
        "id": "chain_file_token",
        "requires": ["FileRead", "TokenMint"],
        "severity": "critical",
        "title": "Leitura de arquivo + forja de token: acesso persistente",
        "impact": "Chave/segredo lido em arquivo alimenta a forja de token confirmada.",
    },
]


def build(store: Store) -> list[str]:
    """Avalia as regras sobre os achados confirmados e grava as cadeias no ledger."""
    findings = store.list_findings()
    by_cap: dict[str, list[str]] = {}
    for finding in findings:
        for cap in finding.get("capabilities", []):
            by_cap.setdefault(cap, []).append(finding["id"])
    store.clear_chains()
    created: list[str] = []
    for rule in RULES:
        if not all(cap in by_cap for cap in rule["requires"]):
            continue
        involved = sorted({fid for cap in rule["requires"] for fid in by_cap[cap]})
        if len(rule["requires"]) > 1 and len(involved) < 2:
            continue  # cadeia composta exige contribuições de achados distintos
        chain_id = store.add_chain(rule["id"], involved, rule["severity"], f"{rule['title']}: {rule['impact']}")
        created.append(chain_id)
    return created


def plan_from_findings(store: Store) -> list[dict[str, Any]]:
    """Transforma achados confirmados em passos de reexecução (com oráculo por classe)."""
    from . import session as session_mod
    from .discovery import (
        EVIL_ORIGIN,
        SSRF_MARKER_RE,
        SSRF_PROBE_VALUE,
        TRAVERSAL_MARKER,
        WAF_PAYLOAD,
        _probe_path,
    )

    steps: list[dict[str, Any]] = []
    for finding in store.list_findings():
        klass = finding["klass"]
        cand = store.candidate_for_finding(finding["id"])
        detail = cand["detail"] if cand else {}
        step: dict[str, Any] | None = None
        if klass == "xss_reflection" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], _XSS_PAYLOAD),
                    "expect": {"status": 200, "body_contains": _XSS_PAYLOAD}}
        elif klass == "sqli_error" and detail.get("sample"):
            value = detail.get("probe_value") or f"{detail.get('base_value', '') or '1'}'"
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], value),
                    "expect": {"body_regex": r"(?i)(sqlite3|sqlstate|syntax error|operationalerror|mysql|postgresql)"}}
        elif klass == "open_redirect" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], EVIL_ORIGIN + "/"),
                    "expect": {"location_contains": "evil.invalid"}}
        elif klass == "path_traversal" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], "../../../../etc/passwd"),
                    "expect": {"body_contains": TRAVERSAL_MARKER}}
        elif klass == "ssrf" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], SSRF_PROBE_VALUE),
                    "expect": {"body_regex": SSRF_MARKER_RE.pattern}}
        elif klass == "ssti" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], "{{7*7}}"),
                    "expect": {"body_contains": "49"}}
        elif klass == "waf_bypass" and detail.get("sample"):
            step = {"method": "GET", "path": _probe_path(detail["sample"], detail["param"], WAF_PAYLOAD),
                    "expect": {"body_contains": WAF_PAYLOAD}}
        elif klass == "upload" and detail.get("file_path"):
            step = {"method": "GET", "path": detail["file_path"],
                    "expect": {"status": 200, "body_contains": detail.get("marker", "dany-upload-ok"),
                               "body_not_contains": "<?php"}}
        elif klass == "cors" and detail.get("endpoint"):
            step = {"method": "GET", "path": detail["endpoint"], "headers": {"Origin": EVIL_ORIGIN},
                    "expect": {"status": 200,
                               "header_contains": {"access-control-allow-origin": "evil.invalid"}}}
        elif klass == "exposed_file":
            step = {"method": "GET", "path": finding["path"], "expect": {"status": 200}}
        elif klass == "ntlm_info":
            step = {"method": "GET", "path": finding["path"],
                    "expect": {"status": 200, "header_contains": {"www-authenticate": "NTLM"}}}
        elif klass == "jwt_none":
            step = {"method": "GET", "path": finding["path"],
                    "headers": {"Authorization": "Bearer " + session_mod.make_none_token()},
                    "expect": {"status": 200}}
        elif klass == "mass_assignment":
            suffix = uuid.uuid4().hex[:10]
            body = json.dumps({"username": f"dany-{suffix}", "email": f"dany-{suffix}@dany.invalid",
                               "password": "Dany-Test-Pass-1", "role": "admin", "is_admin": True})
            step = {"method": "POST", "path": finding["path"], "body": body,
                    "content_type": "application/json",
                    "expect": {"status_min": 200, "body_contains": "admin"}}
        if step:
            step["klass"] = klass
            step["finding_id"] = finding["id"]
            steps.append(step)
    return steps


def execute_plan(store: Store, target, steps: list[dict[str, Any]]) -> dict[str, Any]:
    """Executa os passos em ordem; para no primeiro que falhar e registra evidência."""
    results: list[dict[str, Any]] = []
    for step in steps:
        resp = target.request(
            step.get("method", "GET"),
            step["path"],
            headers=step.get("headers") or None,
            body=step.get("body"),
            content_type=step.get("content_type"),
            note="chain-exec " + str(step.get("klass") or step.get("id") or ""),
        )
        exp = step.get("expect") or {}
        ok = True
        if "status" in exp:
            ok = ok and resp.status == exp["status"]
        if "status_min" in exp:
            ok = ok and resp.status >= exp["status_min"]
        if "body_contains" in exp:
            ok = ok and exp["body_contains"] in resp.text
        if "body_not_contains" in exp:
            ok = ok and exp["body_not_contains"] not in resp.text
        if "body_regex" in exp:
            ok = ok and bool(re.search(exp["body_regex"], resp.text))
        if "location_contains" in exp:
            ok = ok and exp["location_contains"].lower() in resp.header("location").lower()
        for name, needle in (exp.get("header_contains") or {}).items():
            ok = ok and needle in resp.header(name)
        results.append({"step": step.get("klass") or step.get("id"), "ok": bool(ok), "status": resp.status})
        if not ok:
            break
    all_ok = bool(results) and all(item["ok"] for item in results)
    evidence_id = store.add_evidence(
        "chain_execution",
        f"{sum(1 for item in results if item['ok'])}/{len(steps)} passo(s) da cadeia reexecutado(s)",
        {"steps": results, "ok": all_ok},
    )
    store.set_meta("chain_execution", json.dumps({"steps": len(results), "ok": all_ok}))
    return {"ok": all_ok, "executed": len(results), "planned": len(steps),
            "steps": results, "evidence_id": evidence_id}


def summarize(store: Store) -> list[dict[str, Any]]:
    chains = store.list_chains()
    chains.sort(key=lambda c: (-SEVERITY_ORDER.get(c["severity"], 0), c["name"]))
    return chains


def render(store: Store) -> str:
    chains = summarize(store)
    if not chains:
        return "Nenhuma cadeia de impacto: faltam achados confirmados com capacidades combináveis."
    icons = {"critical": "🩸", "high": "🔴", "medium": "🟠", "low": "🟡"}
    lines = []
    for chain in chains:
        icon = icons.get(chain["severity"], "•")
        lines.append(f"{icon} {chain['severity'].upper()} {chain['name']} (achados: {', '.join(chain['findings'])})")
        lines.append(f"   {chain['description']}")
    return "\n".join(lines)
