#!/usr/bin/env python3
"""bb_intent_extract — G2 intent extraction (Run 3, FASE 1).

WB: read code; per route extract
  {intencao_declarada (name, doc, comment), validacao_presente,
   validacao_ausente, invariante_esperada, invariante_nao_checada}
  -> STATE/intent.json. Hypothesis born from the intent x code delta.

BB: infer from behavior {endpoint rejects X when Y, accepts X even when Y}
  -> inferred invariant -> hypothesis. -> STATE/intent-inferred.json.

G2 hypotheses get prior x1.5 in the scorer (applied by bb_loop).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def extract_wb(routes: list[dict]) -> list[dict]:
    """White-box: extract intent per route from declared metadata.

    Each input route dict: {route, method, name?, doc?, comment?,
    validations_present?: [], validations_absent?: [],
    invariants_expected?: [], invariants_unchecked?: []}

    Returns list of intent entries; hypothesis born from delta
    invariante_esperada - invariante_nao_checada.
    """
    out = []
    for r in routes:
        route = r.get("route") or r.get("path") or "/"
        method = (r.get("method") or "GET").upper()
        intent = {
            "route": route,
            "method": method,
            "intencao_declarada": {
                "nome": r.get("name"),
                "doc": r.get("doc"),
                "comentario": r.get("comment"),
            },
            "validacao_presente": r.get("validations_present", []),
            "validacao_ausente": r.get("validations_absent", []),
            "invariante_esperada": r.get("invariants_expected", []),
            "invariante_nao_checada": r.get("invariants_unchecked", []),
        }
        # Delta: expected invariants minus unchecked ones -> hypothesis seed.
        delta = [i for i in intent["invariante_esperada"]
                 if i not in intent["invariante_nao_checada"]]
        intent["hipotese_seed"] = {
            "premissa_do_autor": (
                f"O autor espera que '{i}' se aplique a {method} {route}, "
                f"mas a validação correspondente pode estar ausente."
                for i in delta
            ) if False else (
                f"Esperado para {method} {route}: "
                + "; ".join(delta) if delta else
                f"Sem invariantes declaradas para {method} {route}."
            ),
            "probe_minimo": (
                f"Verificar se {method} {route} enforce cada invariante "
                f"esperada com um probe mínimo."
            ),
            "fonte": "G2",
        }
        out.append(intent)
    return out


def infer_bb(observations: list[dict]) -> list[dict]:
    """Black-box: infer intent from observed behavior.

    Each observation: {endpoint, method, behavior_reject?, behavior_accept?,
    input_example?}

    Infers: "endpoint rejects X when Y, accepts X even when Y" ->
    inferred invariant -> hypothesis.
    """
    out = []
    for o in observations:
        endpoint = o.get("endpoint") or o.get("route") or "/"
        method = (o.get("method") or "GET").upper()
        rejects = o.get("behavior_reject", [])
        accepts = o.get("behavior_accept", [])
        # Inferred invariant: what the endpoint seems to enforce.
        inferred = []
        for rej in rejects:
            inferred.append(f"rejeita {rej}")
        for acc in accepts:
            inferred.append(f"aceita {acc} mesmo quando poderia rejeitar")
        out.append({
            "route": endpoint,
            "method": method,
            "invariante_inferida": inferred,
            "hipotese": {
                "premissa_do_autor": (
                    f"Comportamento observado em {method} {endpoint}: "
                    + ("; ".join(inferred) if inferred else "nenhum padrão inferido")
                ),
                "probe_minimo": (
                    f"Testar {method} {endpoint} com inputs que violem a "
                    f"invariante inferida."
                ),
                "fonte": "G2",
            },
        })
    return out


def save_wb(state_dir: str | Path, routes: list[dict]) -> dict:
    intents = extract_wb(routes)
    path = Path(state_dir) / "intent.json"
    path.write_text(json.dumps(intents, indent=2))
    return {"path": str(path), "count": len(intents)}


def save_bb(state_dir: str | Path, observations: list[dict]) -> dict:
    intents = infer_bb(observations)
    path = Path(state_dir) / "intent-inferred.json"
    path.write_text(json.dumps(intents, indent=2))
    return {"path": str(path), "count": len(intents)}


def g2_prior_multiplier() -> float:
    """G2 hypotheses get prior x1.5 in the scorer."""
    return 1.5


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="G2 intent extraction")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--mode", choices=["wb", "bb"], default="wb")
    ap.add_argument("--routes", help="JSON file of routes (wb)")
    ap.add_argument("--observations", help="JSON file of observations (bb)")
    args = ap.parse_args()

    if args.mode == "wb":
        routes = json.loads(Path(args.routes).read_text()) if args.routes \
            else [{"route": "/api/items", "method": "GET",
                   "name": "list items", "doc": "List all items",
                   "validations_present": ["auth required"],
                   "validations_absent": ["ownership check"],
                   "invariants_expected": ["user sees only own items"],
                   "invariants_unchecked": []}]
        print(json.dumps(save_wb(args.state_dir, routes), indent=2))
    else:
        obs = json.loads(Path(args.observations).read_text()) if args.observations \
            else [{"endpoint": "/api/items", "method": "GET",
                   "behavior_reject": ["unauthenticated request"],
                   "behavior_accept": ["any user_id in body"]}]
        print(json.dumps(save_bb(args.state_dir, obs), indent=2))
