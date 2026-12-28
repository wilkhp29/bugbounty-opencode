"""Ataques contra autenticação e credenciais (escopo estrito, tentativas limitadas).

Inclui: enumeração de usuários por diferença de resposta e teste de credenciais
padrão com famílias pequenas. Nenhuma senha é gravada em evidência/ledger.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any
from urllib.parse import urlencode

from .http import Response, Target
from .store import Store

DEFAULT_CREDENTIALS: list[tuple[str, str]] = [
    ("admin", "admin"),
    ("admin", "password"),
    ("admin", "123456"),
    ("admin", "admin123"),
    ("user", "user"),
    ("test", "test"),
]
FAIL_MARKERS = ("invalid", "incorrect", "unauthorized", "wrong", "not found", "failed", "error", "incorreto", "inválido")
USER_FIELD_RE = re.compile(r"user|email|login|identifier|name|conta|usuario|usuário", re.I)
PASS_FIELD_RE = re.compile(r"pass|senha|pwd|secret", re.I)


def _body(user_field: str, pass_field: str, username: str, password: str, encoding: str) -> tuple[bytes, str]:
    if encoding == "form":
        payload = urlencode({user_field: username, pass_field: password})
        return payload.encode("utf-8"), "application/x-www-form-urlencoded"
    payload = json.dumps({user_field: username, pass_field: password})
    return payload.encode("utf-8"), "application/json"


def _post_login(
    target: Target,
    login_path: str,
    user_field: str,
    pass_field: str,
    username: str,
    password: str,
    encoding: str,
    note: str,
) -> Response:
    body, ctype = _body(user_field, pass_field, username, password, encoding)
    return target.post(login_path, body=body, content_type=ctype, note=note)


def attempt_login(
    target: Target,
    login_path: str,
    user_field: str,
    pass_field: str,
    username: str,
    password: str,
    encoding: str = "json",
    note: str = "auth login",
) -> tuple[bool, Response]:
    """Oráculo de sucesso: 2xx/3xx sem marcador de falha e corpo não vazio."""
    resp = _post_login(target, login_path, user_field, pass_field, username, password, encoding, note)
    text = resp.text.lower()
    looks_ok = resp.status in (200, 201, 204, 302, 303) and bool(resp.body)
    failed = any(marker in text for marker in FAIL_MARKERS)
    return (looks_ok and not failed), resp


def _normalize(text: str, username: str) -> str:
    return text.replace(username, "<u>").strip()


def check_user_enumeration(
    store: Store,
    target: Target,
    login_path: str,
    *,
    user_field: str = "username",
    pass_field: str = "password",
    valid_user: str = "admin",
    invalid_user: str | None = None,
    encoding: str = "json",
) -> list[str]:
    """Compara usuário existente (senha errada) com usuário inexistente."""
    invalid_user = invalid_user or "dany-sem-usuario-" + uuid.uuid4().hex[:8]
    wrong_pass = "Dany-Wrong-Pass-9f3a"
    valid = _post_login(target, login_path, user_field, pass_field, valid_user, wrong_pass, encoding, "auth enum valid-user-probe")
    invalid = _post_login(target, login_path, user_field, pass_field, invalid_user, wrong_pass, encoding, "auth enum invalid-user-control")
    same_status = valid.status == invalid.status
    same_body = _normalize(valid.text, valid_user) == _normalize(invalid.text, invalid_user)
    if same_status and same_body:
        store.add_evidence(
            "user_enumeration_negative",
            f"login {login_path}: respostas iguais para usuário existente e inexistente (HTTP {valid.status})",
            {"login_path": login_path, "status": valid.status},
        )
        return []
    evidence_id = store.add_evidence(
        "user_enumeration",
        f"login {login_path}: respostas distintas para usuário existente vs inexistente ({valid.status} vs {invalid.status})",
        {"login_path": login_path, "status_valid": valid.status, "status_invalid": invalid.status},
    )
    detail = {
        "login_path": login_path,
        "user_field": user_field,
        "pass_field": pass_field,
        "valid_user": valid_user,
        "invalid_user": invalid_user,
        "encoding": encoding,
        "status_valid": valid.status,
        "status_invalid": invalid.status,
    }
    return [
        store.add_candidate(
            "user_enumeration",
            f"Enumeração de usuários no login {login_path}",
            "POST",
            login_path,
            evidence_id,
            f"usuário existente -> HTTP {valid.status}; inexistente -> HTTP {invalid.status}",
            "usuário inexistente com o mesmo corpo de senha errada",
            detail,
        )
    ]


def check_default_credentials(
    store: Store,
    target: Target,
    login_path: str,
    *,
    user_field: str = "username",
    pass_field: str = "password",
    credentials: list[tuple[str, str]] | None = None,
    encoding: str = "json",
) -> list[str]:
    """Tenta uma família pequena de credenciais padrão; para no primeiro acerto."""
    pairs = list(credentials or DEFAULT_CREDENTIALS)
    attempts = 0
    found: tuple[str, str] | None = None
    for username, password in pairs:
        attempts += 1
        ok, _resp = attempt_login(
            target, login_path, user_field, pass_field, username, password, encoding, "auth default-cred"
        )
        if ok:
            found = (username, password)
            break
    # controle negativo: a última tentativa falha não pode ter sido "ok" (já coberto acima)
    if found is None:
        store.add_evidence(
            "default_credentials_negative",
            f"login {login_path}: {attempts} credenciais padrão testadas sem sucesso",
            {"login_path": login_path, "attempts": attempts},
        )
        return []
    username, password = found
    # Reexecução única do acerto para provar reprodutibilidade.
    ok_again, resp = attempt_login(
        target, login_path, user_field, pass_field, username, password, encoding, "auth default-cred rerun"
    )
    if not ok_again:
        store.add_evidence(
            "default_credentials_flaky",
            f"login {login_path}: acerto não se repetiu na reexecução (HTTP {resp.status})",
            {"login_path": login_path, "status": resp.status},
        )
        return []
    evidence_id = store.add_evidence(
        "default_credentials",
        f"login {login_path}: credencial padrão válida para o usuário '{username}' após {attempts} tentativa(s)",
        {"login_path": login_path, "username": username, "attempts": attempts, "status": resp.status},
    )
    title = f"Credenciais padrão aceitas em {login_path} (usuário '{username}')"
    summary = (
        f"POST {login_path}: login com credencial padrão do usuário '{username}' retornou HTTP {resp.status}; "
        f"acerto repetido com sucesso após {attempts} tentativa(s). Senha não persistida no ledger."
    )
    finding_id = store.add_finding(
        "default_credentials", title, "critical", "POST", login_path, evidence_id, summary,
        ["Session", "Role"],
    )
    candidate_id = store.add_candidate(
        "default_credentials",
        title,
        "POST",
        login_path,
        evidence_id,
        f"HTTP {resp.status} com credencial padrão e reexecução confirmada",
        "tentativas anteriores com outras credenciais retornaram falha",
        {"login_path": login_path, "user_field": user_field, "pass_field": pass_field, "encoding": encoding},
        status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]


def auto(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    """Detecta formulário de login no recon e roda enumeração + credenciais padrão."""
    created: list[str] = []
    for form in recon.get("forms", []):
        if form.get("method") != "POST":
            continue
        inputs = form.get("inputs", [])
        user_field = next((name for name in inputs if USER_FIELD_RE.search(name)), None)
        pass_field = next((name for name in inputs if PASS_FIELD_RE.search(name)), None)
        if not user_field or not pass_field:
            continue
        login_path = form["action"]
        created += check_user_enumeration(
            store, target, login_path, user_field=user_field, pass_field=pass_field
        )
        created += check_default_credentials(
            store, target, login_path, user_field=user_field, pass_field=pass_field
        )
        break  # um formulário de login por execução automática
    return created
