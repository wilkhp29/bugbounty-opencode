#!/usr/bin/env python3
"""bb_hypotheses — G4 mandatory reasoning trace (Run 3, FASE 3).

STATE/hypotheses.jsonl extended schema:
  {id, premissa_do_autor, raciocinio (2-3 sentences),
   fonte: matriz|G1|G2|G3|anomalia|composicao|rag,
   evidencia_origem, oracle_pos, oracle_neg, impacto,
   probe_minimo, status, retrieved_patterns}

A hypothesis WITHOUT a trace (raciocinio) does NOT enter the loop.
After N G1 hypotheses: review which premissas render finding vs not;
adjust prior in G3 (STATE/g1-feedback.md).
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

VALID_FONTES = {"matriz", "G1", "G2", "G3", "anomalia", "composicao",
                "rag", "assumption", "G1-LLM", "G2-LLM",
                # Run 10 engine sources.
                "engine-bola", "engine-mass-assignment",
                "engine-business-logic", "engine-payload-xss",
                "engine-sensitive-data", "engine-compose", "engine-anomaly",
                "engine-race",
                # Run 11 browser/XSS/CSRF sources.
                "engine-browser-xss-reflected", "engine-browser-xss-stored",
                "engine-browser-xss-dom", "engine-browser-csrf",
                "engine-browser-clickjacking"}

REQUIRED_FIELDS = {
    "id", "premissa_do_autor", "raciocinio", "fonte", "evidencia_origem",
    "oracle_pos", "oracle_neg", "impacto", "probe_minimo", "status",
    "retrieved_patterns",
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_hypothesis(*, premissa_do_autor: str, raciocinio: str,
                    fonte: str, evidencia_origem: str,
                    oracle_pos: str, oracle_neg: str, impacto: int,
                    probe_minimo: str,
                    retrieved_patterns: list[str] | None = None,
                    status: str = "proposed",
                    hyp_id: str | None = None) -> dict:
    """Build a G4-compliant hypothesis. Raises if trace missing."""
    if not raciocinio or not raciocinio.strip():
        raise ValueError("G4: hypothesis without raciocinio (trace) rejected")
    if fonte not in VALID_FONTES:
        raise ValueError(f"fonte must be one of {sorted(VALID_FONTES)}, got {fonte!r}")
    return {
        "id": hyp_id or f"hyp-{uuid.uuid4().hex[:10]}",
        "premissa_do_autor": premissa_do_autor,
        "raciocinio": raciocinio,
        "fonte": fonte,
        "evidencia_origem": evidencia_origem,
        "oracle_pos": oracle_pos,
        "oracle_neg": oracle_neg,
        "impacto": impacto,
        "probe_minimo": probe_minimo,
        "status": status,
        "retrieved_patterns": retrieved_patterns or [],
        "created_at": _now(),
    }


def validate_hypothesis(h: dict) -> list[str]:
    """Return list of problems (empty == valid)."""
    problems = []
    missing = REQUIRED_FIELDS - set(h)
    if missing:
        problems.append(f"missing fields: {sorted(missing)}")
    if not h.get("raciocinio", "").strip():
        problems.append("G4: raciocinio (trace) empty")
    if h.get("fonte") not in VALID_FONTES:
        problems.append(f"invalid fonte: {h.get('fonte')}")
    if not isinstance(h.get("impacto"), int) or not 1 <= h.get("impacto", 0) <= 5:
        problems.append("impacto must be int 1..5")
    return problems


def append_hypothesis(state_dir: str | Path, h: dict) -> dict:
    """Validate + append to STATE/hypotheses.jsonl. Returns the row."""
    problems = validate_hypothesis(h)
    if problems:
        raise ValueError("; ".join(problems))
    path = Path(state_dir) / "hypotheses.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(h) + "\n")
    return h


def read_hypotheses(state_dir: str | Path) -> list[dict]:
    path = Path(state_dir) / "hypotheses.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def g1_feedback(state_dir: str | Path, g1_hyps: list[dict]) -> dict:
    """After N G1 hypotheses: review which premissas rendered findings.

    Writes STATE/g1-feedback.md and returns the review summary. In the
    synthetic acceptance this records the proposed review; real feedback
    comes from finding outcomes (Run 3 E2E).
    """
    path = Path(state_dir) / "g1-feedback.md"
    lines = ["# G1 feedback (premissa -> rendering)", ""]
    for h in g1_hyps:
        lines.append(f"- **{h['premissa_do_autor']}** "
                     f"(fonte {h['fonte']}, impacto {h['impacto']}): "
                     f"probe `{h['probe_minimo']}`")
    lines.append("")
    lines.append("## Ajuste de prior (G3)")
    lines.append("- Premissas com finding confirmado: prior sobe no G3 do "
                 "domínio correspondente.")
    lines.append("- Premissas sem finding após probe: prior desce; não "
                 "repetir sem nova evidência.")
    path.write_text("\n".join(lines))
    return {"path": str(path), "reviewed": len(g1_hyps)}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="G4 hypothesis schema")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--count", action="store_true")
    args = ap.parse_args()
    if args.count:
        print(json.dumps({"count": len(read_hypotheses(args.state_dir))}))
    else:
        print(json.dumps(read_hypotheses(args.state_dir), indent=2))
