#!/usr/bin/env python3
"""bb_adversarial_intent — G1 adversarial intent questions (Run 3, FASE 0).

Before generating hypotheses from the matrix, every iteration asks these
10 author-assumption questions. Each question challenges a silent assumption
the author likely made. The answers shape the hypothesis's
premissa_do_autor and probe_minimo.

Each G1 hypothesis carries:
  {premissa_do_autor, probe_minimo, oracle_pos, oracle_neg,
   impacto_estimado, reasoning_trace (2-3 sentences), fonte: "G1"}

The questions are a pure data module + a generator that pairs each
question with a minimal probe and oracle pair.
"""
from __future__ import annotations

import json
import sys

# The 10 adversarial questions (Run 3 FASE 0 spec).
G1_QUESTIONS = [
    {
        "id": "g1-quantity-positive",
        "pergunta": "O autor assume que quantity/valor é positivo?",
        "probe_minimo": "Enviar quantity=-1 (ou 0) e observar se o servidor rejeita ou aceita.",
        "oracle_pos": "Servidor aceita quantity negativo e reflete no total (ex.: desconto absurdo).",
        "oracle_neg": "Servidor rejeita quantity<=0 com 400/422 ou normaliza para >=1.",
        "impacto_estimado": 3,
    },
    {
        "id": "g1-coupon-no-stack",
        "pergunta": "Assume que cupom/desconto não acumula?",
        "probe_minimo": "Aplicar 2 cupons em pedidos distintos; verificar desconto total.",
        "oracle_pos": "Desconto total > soma dos individuais (stacking não pretendido).",
        "oracle_neg": "Desconto total == soma dos individuais (stacking por design).",
        "impacto_estimado": 3,
    },
    {
        "id": "g1-role-from-server",
        "pergunta": "Assume que o role vem do servidor, não do body?",
        "probe_minimo": "Enviar {role: 'admin'} no body do POST/PUT de perfil.",
        "oracle_pos": "role do body sobrescreve o do servidor (mass assignment).",
        "oracle_neg": "role vem só do servidor/claim; body ignorado.",
        "impacto_estimado": 4,
    },
    {
        "id": "g1-user-id-mine",
        "pergunta": "Assume que user_id é meu (não outro)?",
        "probe_minimo": "Trocar user_id do request para o de outro usuário test-owned.",
        "oracle_pos": "Servidor aceita user_id alheio e opera sobre ele (IDOR).",
        "oracle_neg": "Servidor deriva user_id da sessão; user_id do body ignorado.",
        "impacto_estimado": 4,
    },
    {
        "id": "g1-passed-checkout",
        "pergunta": "Assume que passei pelo checkout/passo 1?",
        "probe_minimo": "Chamar diretamente a etapa final (ex.: POST /checkout/confirm) sem passar pelas anteriores.",
        "oracle_pos": "Etapa final aceita sem etapas anteriores (state machine pulável).",
        "oracle_neg": "Etapa final exige etapas anteriores (409/400 ou redirect).",
        "impacto_estimado": 3,
    },
    {
        "id": "g1-state-only-on-request",
        "pergunta": "Assume que o estado só muda se eu pedir?",
        "probe_minimo": "Fazer 1 request de leitura e verificar se o estado mudou sozinho.",
        "oracle_pos": "Estado muda sem request (efeito colateral, ex.: contador incrementa no GET).",
        "oracle_neg": "Estado estável entre reads (idempotente).",
        "impacto_estimado": 2,
    },
    {
        "id": "g1-accepted-input-should-not-be",
        "pergunta": "Assume que o input 'aceito' não deveria ser?",
        "probe_minimo": "Enviar input que passa na validação mas viola a regra de negócio (ex.: preço 0).",
        "oracle_pos": "Input válido pela schema mas negócio violado é aceito e persiste.",
        "oracle_neg": "Input validado também respeita a regra de negócio.",
        "impacto_estimado": 3,
    },
    {
        "id": "g1-output-no-internal-field",
        "pergunta": "Assume que o output não expõe campo interno?",
        "probe_minimo": "Inspecionar a resposta de uma API de listagem/detalhe para campos internos (is_admin, internal_id, debug).",
        "oracle_pos": "Campo interno exposto no output (ex.: 'is_admin': true em user público).",
        "oracle_neg": "Output só com campos públicos/documentados.",
        "impacto_estimado": 2,
    },
    {
        "id": "g1-sister-route-validates",
        "pergunta": "Assume que a rota irmã valida e esta também?",
        "probe_minimo": "Testar a mesma ação em rota irmã (ex.: /api/v1/items vs /api/v2/items).",
        "oracle_pos": "Uma rota valida e a irmã não (inconsistência de validação).",
        "oracle_neg": "Ambas as rotas validam igualmente.",
        "impacto_estimado": 3,
    },
    {
        "id": "g1-ui-hides-api-rule",
        "pergunta": "Assume que a UI esconde uma regra que a API não esconde?",
        "probe_minimo": "Chamar a API diretamente (sem UI) com um valor que a UI esconde (ex.: discount>50%).",
        "oracle_pos": "API aceita valor que a UI nunca oferece (regra só na UI).",
        "oracle_neg": "API aplica a mesma regra da UI.",
        "impacto_estimado": 3,
    },
]


def g1_hypotheses(route: str, method: str = "GET",
                  domain: str = "generic") -> list[dict]:
    """Generate G1 hypotheses for one route/action.

    Each hypothesis pairs a question with the route context and adds the
    reasoning_trace (2-3 sentences) and fonte: "G1".
    """
    out = []
    for q in G1_QUESTIONS:
        out.append({
            "id": f"g1-{q['id']}-{route.strip('/').replace('/', '-')}",
            "premissa_do_autor": q["pergunta"],
            "probe_minimo": q["probe_minimo"],
            "oracle_pos": q["oracle_pos"],
            "oracle_neg": q["oracle_neg"],
            "impacto_estimado": q["impacto_estimado"],
            "reasoning_trace": (
                f"A premissa '{q['pergunta']}' para a rota {method} {route} "
                f"no domínio {domain} sugere que o autor não verificou esse "
                f"caso. O probe mínimo testa o caso diretamente e os oracles "
                f"pos/neg distinguem aceitação por design de violação."
            ),
            "fonte": "G1",
            "route": route,
            "method": method,
            "domain": domain,
            "status": "proposed",
        })
    return out


def g1_questions() -> list[dict]:
    """Return the 10 questions (for inspection/reporting)."""
    return G1_QUESTIONS


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="G1 adversarial intent questions")
    ap.add_argument("--route", default="/api/items")
    ap.add_argument("--method", default="GET")
    ap.add_argument("--domain", default="generic")
    args = ap.parse_args()
    print(json.dumps(g1_hypotheses(args.route, args.method, args.domain),
                     indent=2))
