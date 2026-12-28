"""Taxonomia compartilhada: severidade e capacidades por classe de achado."""
from __future__ import annotations

SEVERITY: dict[str, str] = {
    "security_headers": "low",
    "exposed_file": "medium",
    "cors": "medium",
    "xss_reflection": "medium",
    "sqli_error": "high",
    "open_redirect": "low",
    "path_traversal": "high",
    "user_enumeration": "low",
    "default_credentials": "critical",
    "jwt_none": "critical",
    "jwt_weak_secret": "high",
    "mass_assignment": "high",
    "cookie_flags": "low",
    "admin_path": "high",
    "ssrf": "high",
    "ssti": "high",
    "bola": "high",
    "race": "medium",
    "waf_bypass": "medium",
    "upload": "high",
    "cloud_bucket": "high",
    "ntlm_info": "low",
    "token_reuse": "low",
}

# Capacidades concedidas por um achado confirmado (vocabulário alinhado ao runtime Dany).
CAPABILITIES: dict[str, list[str]] = {
    "security_headers": [],
    "exposed_file": ["SecretRead"],
    "cors": ["ReadObject"],
    "xss_reflection": ["Session"],
    "sqli_error": ["DbRead"],
    "open_redirect": ["Redirect"],
    "path_traversal": ["FileRead"],
    "user_enumeration": ["UserEnum"],
    "default_credentials": ["Session", "Role"],
    "jwt_none": ["TokenMint", "Session"],
    "jwt_weak_secret": ["TokenMint", "Session"],
    "mass_assignment": ["Role", "WriteObject"],
    "cookie_flags": [],
    "admin_path": ["Role"],
    "ssrf": ["SsrfInternal"],
    "ssti": ["CodeExec"],
    "bola": ["ReadObject"],
    "race": ["Race"],
    "waf_bypass": [],
    "upload": ["CodeExec"],
    "cloud_bucket": ["SecretRead", "ReadObject"],
    "ntlm_info": [],
    "token_reuse": ["Session"],
}

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
