#!/usr/bin/env python3
"""bb_fluxo04 — Fluxo 04 integration (Run 3, FASE 5).

descoberta -> registro -> revisão (humano decide o que segue para correção).

5a. Finding confirmado pelo agente (provisional_accepted_by_agent)
    -> sanitizar -> inserir em "1 Registro" com origem=agente,
       status=pendente_revisao.
5b. RAG aprende já (insert no corpus; update_score +1).
5c. Humano em "2 Revisão humana" decide: aceito -> 3/4; rejeitado
    -> feedback retroativo no RAG (update_score -1; marcar
       human_review=rejeitado).
5d. Se rejeitado, registrar em STATE/rag-corrections.md.
5e. Contagens separadas: confirmados_agente, aceitos_humano,
    rejeitados_humano, duplicados, falsos_positivos, inconclusivos.
5f. Não alterar contrato do diagrama: humano decide o que segue
    para correção.
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_rag_bridge import RagBridge, sanitize


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- 5a: registro

def register_finding(state_dir: str | Path, finding: dict,
                     bridge: RagBridge | None = None) -> dict:
    """5a: sanitize a provisional finding and insert into "1 Registro".

    Returns the registro entry {id, origem: agente, status:
    pendente_revisao, ...}. Also 5b: RAG learns (insert + score +1).
    """
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    reg_path = state_dir / "registro.jsonl"

    # Sanitize free-text fields (oracle, reproducao, identidade).
    clean = dict(finding)
    for key in ("oracle_pos", "oracle_neg", "identidade_valida",
                "reproducao"):
        if key in clean and isinstance(clean[key], str):
            clean[key] = sanitize(clean[key])

    entry = {
        "id": clean.get("id") or f"reg-{uuid.uuid4().hex[:10]}",
        "finding_id": clean.get("id"),
        "origem": "agente",
        "status": "pendente_revisao",
        "route": clean.get("route"),
        "method": clean.get("method"),
        "classe": clean.get("classe"),
        "oracle_pos": clean.get("oracle_pos"),
        "oracle_neg": clean.get("oracle_neg"),
        "identidade_valida": clean.get("identidade_valida"),
        "impacto": clean.get("impacto", 3),
        "reproducao": clean.get("reproducao"),
        "registrado_em": _now(),
    }
    with reg_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")

    # 5b: RAG learns already (insert pattern + update_score +1).
    if bridge is not None:
        pattern_id = f"pat-{entry['id']}"
        bridge.insert({
            "id": pattern_id,
            "surface": "web",
            "category": "access-control" if clean.get("classe") == "A"
            else "input",
            "technique": f"provisional-{clean.get('classe', 'A')}",
            "maturity": "heuristic",
            "summary": f"{clean.get('route')} {clean.get('method')} "
                       f"provisional finding",
            "domain": "generic",
            "source": "agent",
            "human_review": "pending",
        })
        bridge.update_score(pattern_id, +1.0)

    return entry


# ---------------------------------------------------------------- 5c: revisão

def human_review(state_dir: str | Path, registro_id: str,
                 decision: str, bridge: RagBridge | None = None,
                 reason: str = "") -> dict:
    """5c: human decision in "2 Revisão humana".

    decision: "aceito" | "rejeitado" | "duplicado" | "falso_positivo"
    | "inconclusivo". Returns the review outcome; rejected findings get
    retroactive RAG feedback (5d).
    """
    state_dir = Path(state_dir)
    reg_path = state_dir / "registro.jsonl"
    if not reg_path.exists():
        raise KeyError(f"registro not found: {registro_id}")
    rows = [json.loads(l) for l in reg_path.read_text().splitlines()
            if l.strip()]
    target = next((r for r in rows if r["id"] == registro_id), None)
    if target is None:
        raise KeyError(f"registro not found: {registro_id}")

    valid = {"aceito", "rejeitado", "duplicado", "falso_positivo",
             "inconclusivo"}
    if decision not in valid:
        raise ValueError(f"decision must be one of {sorted(valid)}")

    target["status"] = decision
    target["revisado_em"] = _now()
    if reason:
        target["motivo"] = sanitize(reason)
    # Rewrite the line (registro is a ledger; review updates status).
    reg_path.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n")

    # 5d: retroactive RAG feedback on rejection.
    if bridge is not None and decision == "rejeitado":
        pattern_id = f"pat-{registro_id}"
        try:
            bridge.update_score(pattern_id, -1.0)
            bridge.mark_review(pattern_id, "rejected")
        except KeyError:
            pass  # pattern not in local bridge; recorded in corrections.

    # 5e: separate counts.
    counts = tally_counts(state_dir)
    counts["last_decision"] = decision
    counts["last_registro_id"] = registro_id

    # 5d: record rejection in corrections ledger.
    if decision == "rejeitado":
        corr_path = state_dir / "rag-corrections.md"
        with corr_path.open("a", encoding="utf-8") as fh:
            fh.write(f"- **{registro_id}** rejeitado por humano"
                     f"{': ' + reason if reason else ''} "
                     f"({_now()}) — feedback retroativo aplicado ao RAG.\n")

    return counts


# ---------------------------------------------------------------- 5e: contagens

def tally_counts(state_dir: str | Path) -> dict:
    """Separate counts: confirmados_agente, aceitos_humano,
    rejeitados_humano, duplicados, falsos_positivos, inconclusivos."""
    reg_path = Path(state_dir) / "registro.jsonl"
    if not reg_path.exists():
        return {
            "confirmados_agente": 0, "aceitos_humano": 0,
            "rejeitados_humano": 0, "duplicados": 0,
            "falsos_positivos": 0, "inconclusivos": 0,
            "pendentes": 0,
        }
    rows = [json.loads(l) for l in reg_path.read_text().splitlines()
            if l.strip()]
    counts = {
        "confirmados_agente": sum(
            1 for r in rows
            if r.get("status") in ("provisional_accepted_by_agent",
                                   "pendente_revisao")),
        "aceitos_humano": sum(1 for r in rows
                              if r.get("status") == "aceito"),
        "rejeitados_humano": sum(1 for r in rows
                                 if r.get("status") == "rejeitado"),
        "duplicados": sum(1 for r in rows
                          if r.get("status") == "duplicado"),
        "falsos_positivos": sum(1 for r in rows
                                if r.get("status") == "falso_positivo"),
        "inconclusivos": sum(1 for r in rows
                             if r.get("status") == "inconclusivo"),
        "pendentes": sum(1 for r in rows
                         if r.get("status") == "pendente_revisao"),
    }
    return counts


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="fluxo 04 integration")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--tally", action="store_true")
    args = ap.parse_args()
    if args.tally:
        print(json.dumps(tally_counts(args.state_dir), indent=2))
    else:
        print(json.dumps({"use": "register_finding / human_review"}))
