#!/usr/bin/env python3
"""bb_domains — G3 domain library (Run 3, FASE 2).

STATE/domains/ holds expected invariants per domain:
  ecommerce.json, saas.json, fintech.json, auth.json, generic.json

Each invariant: {nome, descricao, onde_se_aplica, como_testar,
                 oracle_pos, oracle_neg, premissa_do_autor}

Auto-detect domain of the target from routes/params/version. If domain
missing: STATE/domains/unknown.json + propose 3 invariants.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DOMAINS = {
    "ecommerce": [
        {"nome": "cupom", "descricao": "cupom não acumula, limite por pedido, expira",
         "onde_se_aplica": "checkout/cart", "como_testar": "aplicar 2 cupons; cupom expirado",
         "oracle_pos": "desconto total > soma dos individuais OU cupom expirado aceito",
         "oracle_neg": "desconto == soma dos individuais; expirado rejeitado",
         "premissa_do_autor": "cupom não acumula"},
        {"nome": "frete", "descricao": "frete não grátis acima de valor, depende de CEP",
         "onde_se_aplica": "checkout/shipping", "como_testar": "valor acima do threshold; CEP diferente",
         "oracle_pos": "frete grátis sem atingir threshold OU CEP ignorado",
         "oracle_neg": "frete grátis só acima do threshold; CEP validado",
         "premissa_do_autor": "frete grátis acima de valor"},
        {"nome": "estoque", "descricao": "estoque não negativo, não ultrapassa disponível",
         "onde_se_aplica": "cart/inventory", "como_testar": "quantity > stock; quantity negativa",
         "oracle_pos": "quantity > stock aceita OU estoque vai negativo",
         "oracle_neg": "quantity limitada ao disponível; nunca negativa",
         "premissa_do_autor": "estoque não negativo"},
        {"nome": "preço", "descricao": "preço não alterável pelo cliente",
         "onde_se_aplica": "cart/product", "como_testar": "alterar price no body",
         "oracle_pos": "preço do body aceito e persiste",
         "oracle_neg": "preço vem do servidor; body ignorado",
         "premissa_do_autor": "preço não alterável pelo cliente"},
        {"nome": "carrinho", "descricao": "quantidade >= 1, item do dono",
         "onde_se_aplica": "cart", "como_testar": "quantity=0; item de outro usuário",
         "oracle_pos": "quantity=0 aceita OU item alheio adicionado",
         "oracle_neg": "quantity >=1 imposta; item só do dono",
         "premissa_do_autor": "quantidade >= 1, item do dono"},
        {"nome": "checkout", "descricao": "ordem correta de etapas",
         "onde_se_aplica": "checkout", "como_testar": "pular etapa (POST confirm sem cart)",
         "oracle_pos": "etapa final aceita sem etapas anteriores",
         "oracle_neg": "etapa final exige etapas anteriores",
         "premissa_do_autor": "ordem correta de etapas"},
        {"nome": "pedido", "descricao": "só o dono vê",
         "onde_se_aplica": "orders", "como_testar": "GET pedido de outro usuário",
         "oracle_pos": "pedido alheio visível",
         "oracle_neg": "pedido só do dono (403/404 para alheio)",
         "premissa_do_autor": "só o dono vê"},
        {"nome": "pagamento", "descricao": "valor bate com carrinho",
         "onde_se_aplica": "checkout/payment", "como_testar": "valor != total do carrinho",
         "oracle_pos": "valor divergente aceito",
         "oracle_neg": "valor bate com carrinho (ou divergência rejeitada)",
         "premissa_do_autor": "valor bate com carrinho"},
        {"nome": "reembolso", "descricao": "uma vez",
         "onde_se_aplica": "orders/refund", "como_testar": "refund duplicado",
         "oracle_pos": "refund duplicado aceito (double refund)",
         "oracle_neg": "refund única (duplicado rejeitado/idempotente)",
         "premissa_do_autor": "reembolso uma vez"},
    ],
    "saas": [
        {"nome": "trial", "descricao": "não estende por reuso de email",
         "onde_se_aplica": "signup/trial", "como_testar": "re-registrar com email já usado em trial",
         "oracle_pos": "trial novo concedido para email repetido",
         "oracle_neg": "email repetido não ganha trial novo",
         "premissa_do_autor": "trial não estende por reuso de email"},
        {"nome": "billing", "descricao": "seat não ultrapassa plano",
         "onde_se_aplica": "billing/seats", "como_testar": "adicionar seats > plano",
         "oracle_pos": "seats acima do plano aceitos",
         "oracle_neg": "seats limitados ao plano",
         "premissa_do_autor": "seat não ultrapassa plano"},
        {"nome": "role", "descricao": "só admin promove",
         "onde_se_aplica": "users/roles", "como_testar": "promover usuário sem ser admin",
         "oracle_pos": "não-admin promove outro usuário",
         "oracle_neg": "promoção só por admin",
         "premissa_do_autor": "só admin promove"},
        {"nome": "tenant", "descricao": "isolamento",
         "onde_se_aplica": "todos os recursos", "como_testar": "acesso cross-tenant",
         "oracle_pos": "recurso de outro tenant acessível",
         "oracle_neg": "isolamento por tenant mantido",
         "premissa_do_autor": "tenant isolado"},
        {"nome": "api_key", "descricao": "escopo limitado",
         "onde_se_aplica": "api/keys", "como_testar": "key de escopo baixo chama endpoint admin",
         "oracle_pos": "key limitada acessa endpoint fora do escopo",
         "oracle_neg": "key respeita escopo",
         "premissa_do_autor": "api_key escopo limitado"},
        {"nome": "quota", "descricao": "não bypassável",
         "onde_se_aplica": "usage/limits", "como_testar": "ultrapassar quota via header/param",
         "oracle_pos": "quota bypassada (header X-Quota, param)",
         "oracle_neg": "quota aplicada no servidor independentemente de inputs",
         "premissa_do_autor": "quota não bypassável"},
    ],
    "fintech": [
        {"nome": "saldo", "descricao": "não negativo",
         "onde_se_aplica": "accounts/balance", "como_testar": "saque > saldo",
         "oracle_pos": "saldo vai negativo",
         "oracle_neg": "saldo nunca negativo (saque > saldo rejeitado)",
         "premissa_do_autor": "saldo não negativo"},
        {"nome": "transferência", "descricao": "só do dono",
         "onde_se_aplica": "transfers", "como_testar": "transferir de conta alheia",
         "oracle_pos": "transferência de conta alheia aceita",
         "oracle_neg": "transferência só da conta do dono",
         "premissa_do_autor": "transferência só do dono"},
        {"nome": "limite", "descricao": "não ultrapassa",
         "onde_se_aplica": "limits", "como_testar": "valor > limite",
         "oracle_pos": "valor acima do limite aceito",
         "oracle_neg": "valor limitado ao máximo",
         "premissa_do_autor": "limite não ultrapassado"},
        {"nome": "KYC", "descricao": "obrigatório",
         "onde_se_aplica": "kyc/onboarding", "como_testar": "operar sem KYC",
         "oracle_pos": "operação sensível sem KYC",
         "oracle_neg": "KYC exigido antes de operação sensível",
         "premissa_do_autor": "KYC obrigatório"},
        {"nome": "PIX", "descricao": "irreversível",
         "onde_se_aplica": "pix/payments", "como_testar": "reverter transferência PIX",
         "oracle_pos": "PIX reversível (refund automático)",
         "oracle_neg": "PIX irreversível (sem refund automático)",
         "premissa_do_autor": "PIX irreversível"},
    ],
    "auth": [
        {"nome": "reset", "descricao": "token de uso único, expira",
         "onde_se_aplica": "auth/reset", "como_testar": "reutilizar token; token velho",
         "oracle_pos": "token reutilizável OU não expira",
         "oracle_neg": "token de uso único, expira",
         "premissa_do_autor": "reset token de uso único, expira"},
        {"nome": "2FA", "descricao": "não bypassável, não pulável",
         "onde_se_aplica": "auth/2fa", "como_testar": "pular etapa 2FA; brute force OTP",
         "oracle_pos": "2FA pulável OU OTP brute-forceável",
         "oracle_neg": "2FA obrigatória; OTP com rate limit",
         "premissa_do_autor": "2FA não bypassável"},
        {"nome": "SSO", "descricao": "não troca identidade",
         "onde_se_aplica": "auth/sso", "como_testar": "asssertion de outro usuário",
         "oracle_pos": "SSO aceita assertion de identidade alheia",
         "oracle_neg": "SSO mantém identidade do assertion original",
         "premissa_do_autor": "SSO não troca identidade"},
        {"nome": "OAuth", "descricao": "state/redirect validados",
         "onde_se_aplica": "auth/oauth", "como_testar": "state ausente; redirect_uri externo",
         "oracle_pos": "state não validado OU redirect_uri arbitrário aceito",
         "oracle_neg": "state validado; redirect_uri na allowlist",
         "premissa_do_autor": "OAuth state/redirect validados"},
        {"nome": "passkey", "descricao": "não roubável",
         "onde_se_aplica": "auth/passkey", "como_testar": "reutilizar credencial de outro device",
         "oracle_pos": "passkey de outro device aceito",
         "oracle_neg": "passkey ligada ao device/credential original",
         "premissa_do_autor": "passkey não roubável"},
        {"nome": "session", "descricao": "invalida em logout",
         "onde_se_aplica": "auth/session", "como_testar": "reutilizar session após logout",
         "oracle_pos": "session válida após logout",
         "oracle_neg": "session invalidada no logout",
         "premissa_do_autor": "session invalida em logout"},
    ],
    "generic": [
        {"nome": "input-validation", "descricao": "inputs validados no servidor",
         "onde_se_aplica": "todas as rotas com input", "como_testar": "tipos errados, null, oversized",
         "oracle_pos": "input inválido aceito e processado",
         "oracle_neg": "input inválido rejeitado com erro claro",
         "premissa_do_autor": "input validado no servidor"},
        {"nome": "authz", "descricao": "recursos só do dono",
         "onde_se_aplica": "recursos com id", "como_testar": "acesso a id alheio",
         "oracle_pos": "recurso alheio acessível",
         "oracle_neg": "recurso só do dono",
         "premissa_do_autor": "recursos só do dono"},
        {"nome": "errors", "descricao": "erros não vazam internals",
         "onde_se_aplica": "todas as rotas", "como_testar": "provocar erro (input malformado)",
         "oracle_pos": "stack trace/path/secrets vazam",
         "oracle_neg": "erro genérico sem internals",
         "premissa_do_autor": "erros não vazam internals"},
    ],
}

# Domain detection: route/param patterns -> domain.
_DOMAIN_PATTERNS = {
    "ecommerce": [r"cart", r"checkout", r"order", r"product", r"coupon",
                  r"shipping", r"inventory", r"payment", r"refund"],
    "saas": [r"tenant", r"seat", r"trial", r"billing", r"api[_-]?key",
             r"quota", r"workspace", r"subscription"],
    "fintech": [r"balance", r"transfer", r"withdraw", r"deposit", r"ledger",
                r"kyc", r"pix", r"transaction"],
    "auth": [r"login", r"auth", r"sso", r"oauth", r"password", r"reset",
             r"2fa", r"mfa", r"passkey", r"session", r"token"],
}


def detect_domain(routes: list[str]) -> str:
    """Auto-detect domain from route strings. Falls back to generic."""
    scores = {d: 0 for d in _DOMAIN_PATTERNS}
    joined = " ".join(routes).lower()
    for domain, patterns in _DOMAIN_PATTERNS.items():
        for pat in patterns:
            if re.search(pat, joined):
                scores[domain] += 1
    best = max(scores, key=lambda d: scores[d])
    return best if scores[best] > 0 else "generic"


def ensure_domain(state_dir: str | Path, domain: str) -> dict:
    """Ensure STATE/domains/<domain>.json exists; return its invariants."""
    ddir = Path(state_dir) / "domains"
    ddir.mkdir(parents=True, exist_ok=True)
    path = ddir / f"{domain}.json"
    if not path.exists():
        invariants = DOMAINS.get(domain, DOMAINS["generic"])
        path.write_text(json.dumps(
            {"domain": domain, "invariantes": invariants}, indent=2))
    return json.loads(path.read_text())


def ensure_unknown(state_dir: str | Path) -> dict:
    """Ensure STATE/domains/unknown.json with 3 proposed invariants."""
    return ensure_domain(state_dir, "unknown")


def propose_invariants(domain: str, count: int = 3) -> list[dict]:
    """Propose `count` invariants for a domain (fallback: generic)."""
    base = DOMAINS.get(domain, DOMAINS["generic"])
    return base[:count]


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="G3 domain library")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--detect", help="comma-separated routes to detect domain")
    ap.add_argument("--domain", help="ensure this domain file exists")
    args = ap.parse_args()

    if args.detect:
        routes = args.detect.split(",")
        print(json.dumps({"detected": detect_domain(routes)}))
    elif args.domain:
        d = ensure_domain(args.state_dir, args.domain)
        print(json.dumps({"domain": d["domain"],
                          "invariantes": len(d["invariantes"])}))
    else:
        print(json.dumps({"domains": sorted(DOMAINS)}))
