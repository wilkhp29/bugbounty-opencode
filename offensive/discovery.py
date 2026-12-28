"""Descoberta automatizada de vulnerabilidades: gera candidatos com oráculo e controle.

Cada verificador cria um candidato (nunca um achado confirmado). A confirmação
fica em `offensive.exploit`, que repete o oráculo e compara com o controle.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

from .http import Target
from .store import Store

CLASSES = [
    "security_headers",
    "exposed_file",
    "cors",
    "xss_reflection",
    "sqli_error",
    "open_redirect",
    "path_traversal",
    "ssrf",
    "ssti",
    "waf_bypass",
    "upload",
    "ntlm_info",
]

SQL_ERROR_RE = re.compile(
    r"(sqlite3|sqlite error|operationalerror|you have an error in your sql|"
    r"unclosed quotation|sqlstate|mysql syntax|postgresql.*error|ora-\d{5}|"
    r"quoted string not properly terminated|syntax error at or near)",
    re.I,
)
TRAVERSAL_MARKER = "root:x:0:0:"
CANARY_PREFIX = "danyX7f3a"
EVIL_ORIGIN = "https://evil.invalid"

FILE_CHECKS: list[tuple[str, re.Pattern[str], str]] = [
    ("/.env", re.compile(r"(?m)^[A-Za-z_][A-Za-z0-9_]{1,}=.+$"), "arquivo .env com pares chave=valor"),
    ("/.git/HEAD", re.compile(r"(?m)^ref:\s"), "HEAD do repositório git exposto"),
    ("/sitemap.xml", re.compile(r"<urlset", re.I), "sitemap XML exposto"),
    ("/.well-known/security.txt", re.compile(r"(?im)^contact:"), "security.txt exposto"),
]

SSRF_MARKER_RE = re.compile(
    r"(ami-id|instance-id|computemetadata|meta-data/ami|iam/security-credentials|internal-service)", re.I
)
SSRF_PROBE_VALUE = "http://169.254.169.254/latest/meta-data/"
WAF_PAYLOAD = "<script>alert(1)</script>"
UPLOAD_MARKER = "dany-upload-ok"
UPLOAD_PATH_RE = re.compile(r"(upload|avatar|attachment|import)", re.I)

REDIRECT_PARAMS = {
    "next", "url", "redirect", "redirect_url", "redirect_uri", "return", "returnurl",
    "return_url", "continue", "dest", "destination", "target", "r", "to", "back",
    "callback", "goto",
}
URL_PARAMS = {
    "url", "uri", "endpoint", "fetch", "proxy", "link", "remote", "src", "host",
    "site", "webhook", "resource", "image", "load", "dest", "destination", "target",
}
PATH_PARAMS = {
    "file", "path", "filename", "filepath", "page", "doc", "document", "download",
    "template", "view", "name", "dir", "folder", "include", "img", "image", "src",
}
SECURITY_HEADER_CHECKS = [
    ("x-frame-options/csp", ("content-security-policy", "x-frame-options")),
    ("x-content-type-options", ("x-content-type-options",)),
    ("referrer-policy", ("referrer-policy",)),
    ("permissions-policy", ("permissions-policy",)),
]


def _probe_path(sample: str, param: str, value: str, *, raw: bool = False) -> str:
    """Reescreve o parâmetro no sample; por padrão codifica a query (raw=True envia literal)."""
    parts = urlsplit(sample)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    replaced = False
    out = []
    for key, original in pairs:
        if key == param and not replaced:
            out.append((key, value))
            replaced = True
        else:
            out.append((key, original))
    if not replaced:
        out.append((param, value))
    query = "&".join(f"{key}={value}" for key, value in out) if raw else urlencode(out, safe="")
    result = parts.path or "/"
    if query:
        result += "?" + query
    return result


def _param_map(sample: str) -> dict[str, str]:
    parts = urlsplit(sample)
    out: dict[str, str] = {}
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        out.setdefault(key, value)
    return out


def check_security_headers(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    resp = target.get("/", note="discovery headers")
    headers = resp.headers
    missing: list[str] = []
    for label, names in SECURITY_HEADER_CHECKS:
        if not any(name in headers for name in names):
            missing.append(label)
    if resp.url.startswith("https://") and "strict-transport-security" not in headers:
        missing.append("strict-transport-security")
    if not missing:
        return []
    evidence_id = store.add_evidence(
        "security_headers", f"cabeçalhos ausentes na raiz: {', '.join(missing)}", {"missing": missing}
    )
    detail = {"missing": missing}
    return [
        store.add_candidate(
            "security_headers",
            f"Cabeçalhos de segurança ausentes: {', '.join(missing)}",
            "GET",
            "/",
            evidence_id,
            "cabeçalhos ausentes na resposta da raiz",
            "cabeçalhos presentes num controle",
            detail,
        )
    ]


def check_exposed_files(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    created: list[str] = []
    control = target.get("/__dany_does_not_exist__", note="discovery control")
    for path, pattern, label in FILE_CHECKS:
        resp = target.get(path, note="discovery file")
        if resp.status != 200:
            continue
        text = resp.text
        if not pattern.search(text):
            continue
        if path == "/.env" and "<html" in text[:200].lower():
            continue
        evidence_id = store.add_evidence(
            "exposed_file",
            f"{label}: {path} HTTP 200, {len(resp.body)} bytes",
            {"path": path, "status": resp.status, "bytes": len(resp.body)},
        )
        created.append(
            store.add_candidate(
                "exposed_file",
                f"Arquivo exposto: {path} ({label})",
                "GET",
                path,
                evidence_id,
                f"HTTP 200 com assinatura de {label}",
                f"controle {control.status} (caminho inexistente)",
                {"path": path, "marker": label},
            )
        )
    return created


def check_cors(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    created: list[str] = []
    endpoints = [e for e in recon.get("endpoints", []) if e["path"].startswith("/api")]
    for endpoint in endpoints[:8]:
        path = endpoint["path"]
        probe = target.get(path, headers={"Origin": EVIL_ORIGIN}, note="discovery cors")
        acao = probe.header("access-control-allow-origin")
        acac = probe.header("access-control-allow-credentials").lower()
        if acao != EVIL_ORIGIN:
            continue
        control = target.get(path, note="discovery cors control")
        control_acao = control.header("access-control-allow-origin")
        if control_acao == EVIL_ORIGIN:
            continue  # envia a todos por padrão; não é reflexão distinguível
        evidence_id = store.add_evidence(
            "cors",
            f"CORS reflete origem: {path} ACAO={acao} ACAC={acac or 'ausente'}",
            {"endpoint": path, "acao": acao, "acac": acac},
        )
        created.append(
            store.add_candidate(
                "cors",
                f"CORS com origem refletida em {path}",
                "GET",
                path,
                evidence_id,
                f"ACAO={acao} ACAC={acac or 'ausente'} com Origin de atacante",
                f"sem Origin: ACAO={control_acao or 'ausente'}",
                {"endpoint": path, "origin": EVIL_ORIGIN, "credentials": acac == "true"},
            )
        )
    return created


def _multipart(field: str, filename: str, content: str) -> tuple[bytes, str]:
    boundary = "----dany" + uuid.uuid4().hex[:16]
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: application/x-php\r\n\r\n"
        f"{content}\r\n"
        f"--{boundary}--\r\n"
    ).encode("utf-8")
    return body, f"multipart/form-data; boundary={boundary}"


def _upload_url(response_text: str) -> str:
    """Extrai a URL/caminho do arquivo enviado de uma resposta JSON de upload."""
    try:
        data = json.loads(response_text)
    except Exception:
        return ""
    if isinstance(data, dict):
        for key in ("url", "path", "location", "file"):
            value = data.get(key)
            if isinstance(value, str) and value.startswith(("/", "http://", "https://")):
                return value
    return ""


def check_upload(store: Store, target: Target, recon: dict[str, Any]) -> list[str]:
    """Envia .php sintético e confirma execução: a saída do echo aparece sem o código fonte."""
    for endpoint in recon.get("endpoints", []):
        path = endpoint["path"]
        if endpoint.get("params") or not UPLOAD_PATH_RE.search(path):
            continue
        filename = f"dany-{uuid.uuid4().hex[:8]}.php"
        payload = f"<?php echo '{UPLOAD_MARKER}'; ?>"
        body, ctype = _multipart("file", filename, payload)
        resp = target.post(path, body=body, content_type=ctype, note="discovery upload")
        if resp.status not in (200, 201, 202, 204):
            continue
        url = _upload_url(resp.text)
        if not url:
            continue
        try:
            fetched = target.get(url, note="discovery upload fetch")
        except Exception:
            continue
        executed = fetched.status == 200 and UPLOAD_MARKER in fetched.text and "<?php" not in fetched.text
        if not executed:
            continue
        evidence_id = store.add_evidence(
            "upload",
            f"arquivo .php enviado em {path} e executado em {url}",
            {"upload_path": path, "file_path": url, "marker": UPLOAD_MARKER},
        )
        return [store.add_candidate(
            "upload",
            f"Upload de .php executado em {path}",
            "POST",
            path,
            evidence_id,
            f"GET {url} devolve a saída '{UPLOAD_MARKER}' sem o código-fonte",
            "arquivo sem execução (código-fonte ou 404)",
            {"upload_path": path, "file_path": url, "filename": filename, "marker": UPLOAD_MARKER},
        )]
    return []


def check_parameters(store: Store, target: Target, recon: dict[str, Any], classes: set[str]) -> list[str]:
    created: list[str] = []
    endpoints = [e for e in recon.get("endpoints", []) if e.get("params") and "?" in e.get("sample", "")]
    for endpoint in endpoints[:12]:
        path = endpoint["path"]
        sample = endpoint["sample"]
        base_values = _param_map(sample)
        for param in endpoint["params"][:6]:
            base_value = base_values.get(param, "")
            baseline = None

            def get_baseline():
                nonlocal baseline
                if baseline is None:
                    baseline = target.get(sample, note="discovery baseline")
                return baseline

            if "xss_reflection" in classes:
                canary = f"<{CANARY_PREFIX}>"
                probe = target.get(_probe_path(sample, param, canary), note="discovery xss")
                base = get_baseline()
                if probe.status and canary in probe.text and canary not in base.text:
                    evidence_id = store.add_evidence(
                        "xss_reflection",
                        f"reflexão crua em {path}?{param} (HTTP {probe.status})",
                        {"path": path, "param": param, "status": probe.status},
                    )
                    created.append(
                        store.add_candidate(
                            "xss_reflection",
                            f"Reflexão de HTML sem escape em {path} ({param})",
                            "GET",
                            path,
                            evidence_id,
                            f"canário {canary} refletido sem escape",
                            f"baseline {base.status} sem canário",
                            {"sample": sample, "param": param, "base_value": base_value, "canary": canary},
                        )
                    )

            if "ssrf" in classes and param.lower() in URL_PARAMS:
                probe = target.get(_probe_path(sample, param, SSRF_PROBE_VALUE), note="discovery ssrf")
                base = get_baseline()
                marker = SSRF_MARKER_RE.search(probe.text)
                if marker and not SSRF_MARKER_RE.search(base.text):
                    evidence_id = store.add_evidence(
                        "ssrf",
                        f"conteúdo de metadados internos em {path}?{param} (HTTP {probe.status})",
                        {"path": path, "param": param, "status": probe.status, "marker": marker.group(0)[:40]},
                    )
                    created.append(
                        store.add_candidate(
                            "ssrf",
                            f"SSRF: parâmetro {param} busca URL interna em {path}",
                            "GET",
                            path,
                            evidence_id,
                            f"resposta contém marcador interno '{marker.group(0)[:40]}'",
                            f"baseline {base.status} sem marcador interno",
                            {"sample": sample, "param": param, "base_value": base_value,
                             "probe_value": SSRF_PROBE_VALUE},
                        )
                    )

            if "ssti" in classes:
                probe = target.get(_probe_path(sample, param, "{{7*7}}"), note="discovery ssti")
                base = get_baseline()
                if probe.status and "49" in probe.text and "49" not in base.text:
                    evidence_id = store.add_evidence(
                        "ssti",
                        f"expressão de template avaliada em {path}?{param} (HTTP {probe.status})",
                        {"path": path, "param": param, "status": probe.status},
                    )
                    created.append(
                        store.add_candidate(
                            "ssti",
                            f"Injeção de template (SSTI) em {path} ({param})",
                            "GET",
                            path,
                            evidence_id,
                            "'{{7*7}}' avaliado como '49'",
                            f"baseline {base.status} sem '49'",
                            {"sample": sample, "param": param, "base_value": base_value,
                             "probe_value": "{{7*7}}"},
                        )
                    )

            if "waf_bypass" in classes:
                raw_probe = target.get(
                    _probe_path(sample, param, WAF_PAYLOAD, raw=True), note="discovery waf raw"
                )
                blocked = raw_probe.status in (403, 406, 429) or WAF_PAYLOAD not in raw_probe.text
                if blocked and raw_probe.status != 0:
                    encoded = target.get(
                        _probe_path(sample, param, WAF_PAYLOAD), note="discovery waf encoded"
                    )
                    if encoded.status == 200 and WAF_PAYLOAD in encoded.text:
                        evidence_id = store.add_evidence(
                            "waf_bypass",
                            f"payload cru bloqueado (HTTP {raw_probe.status}) e variante codificada refletida em {path}?{param}",
                            {"path": path, "param": param, "raw_status": raw_probe.status,
                             "encoded_status": encoded.status},
                        )
                        created.append(
                            store.add_candidate(
                                "waf_bypass",
                                f"Evasão de WAF por codificação em {path} ({param})",
                                "GET",
                                path,
                                evidence_id,
                                f"payload cru bloqueado (HTTP {raw_probe.status}); '%3Cscript%3E' refletido (HTTP {encoded.status})",
                                "mesma requisição sem codificação é bloqueada",
                                {"sample": sample, "param": param, "base_value": base_value,
                                 "payload": WAF_PAYLOAD},
                            )
                        )

            if "sqli_error" in classes:
                value = f"{base_value or '1'}'"
                probe = target.get(_probe_path(sample, param, value), note="discovery sqli")
                base = get_baseline()
                match = SQL_ERROR_RE.search(probe.text)
                if match and not SQL_ERROR_RE.search(base.text):
                    evidence_id = store.add_evidence(
                        "sqli_error",
                        f"erro de SQL em {path}?{param} (HTTP {probe.status})",
                        {"path": path, "param": param, "status": probe.status, "signature": match.group(0)[:40]},
                    )
                    created.append(
                        store.add_candidate(
                            "sqli_error",
                            f"Erro de SQL com aspas em {path} ({param})",
                            "GET",
                            path,
                            evidence_id,
                            f"assinatura de erro SQL: {match.group(0)[:40]}",
                            f"baseline {base.status} sem erro SQL",
                            {"sample": sample, "param": param, "base_value": base_value, "probe_value": value},
                        )
                    )

            if "open_redirect" in classes and param.lower() in REDIRECT_PARAMS:
                probe = target.get(_probe_path(sample, param, EVIL_ORIGIN + "/"), note="discovery redirect")
                location = probe.header("location")
                if probe.status in (301, 302, 303, 307, 308) and "evil.invalid" in location.lower():
                    evidence_id = store.add_evidence(
                        "open_redirect",
                        f"redirecionamento externo em {path}?{param} -> {probe.status}",
                        {"path": path, "param": param, "status": probe.status},
                    )
                    created.append(
                        store.add_candidate(
                            "open_redirect",
                            f"Redirecionamento aberto em {path} ({param})",
                            "GET",
                            path,
                            evidence_id,
                            f"HTTP {probe.status} Location para evil.invalid",
                            "parâmetro sem URL externa",
                            {"sample": sample, "param": param, "base_value": base_value},
                        )
                    )

            if "path_traversal" in classes and param.lower() in PATH_PARAMS:
                probe = target.get(
                    _probe_path(sample, param, "../../../../etc/passwd"), note="discovery traversal"
                )
                if TRAVERSAL_MARKER in probe.text:
                    evidence_id = store.add_evidence(
                        "path_traversal",
                        f"marcador de /etc/passwd em {path}?{param} (HTTP {probe.status})",
                        {"path": path, "param": param, "status": probe.status},
                    )
                    created.append(
                        store.add_candidate(
                            "path_traversal",
                            f"Travessia de caminho em {path} ({param})",
                            "GET",
                            path,
                            evidence_id,
                            "marcador 'root:x:0:0:' na resposta",
                            "valor original sem marcador",
                            {"sample": sample, "param": param, "base_value": base_value},
                        )
                    )
    return created


def run(store: Store, target: Target, classes: list[str] | None = None) -> list[str]:
    """Executa os verificadores de descoberta e devolve os IDs de candidatos criados."""
    from .recon import load_recon

    recon = load_recon(store)
    if not recon:
        raise RuntimeError("rode 'recon' antes de 'discover' (nenhuma evidência de recon encontrada)")
    selected = set(classes) if classes else set(CLASSES)
    unknown = selected - set(CLASSES)
    if unknown:
        raise ValueError(f"classes desconhecidas: {', '.join(sorted(unknown))}")
    created: list[str] = []
    if "security_headers" in selected:
        created += check_security_headers(store, target, recon)
    if "exposed_file" in selected:
        created += check_exposed_files(store, target, recon)
    if "cors" in selected:
        created += check_cors(store, target, recon)
    if "upload" in selected:
        created += check_upload(store, target, recon)
    if "ntlm_info" in selected:
        from . import ad

        created += ad.check_ntlm(store, target, "/")
    param_classes = selected & {
        "xss_reflection", "sqli_error", "open_redirect", "path_traversal",
        "ssrf", "ssti", "waf_bypass",
    }
    if param_classes:
        created += check_parameters(store, target, recon, param_classes)
    return created
