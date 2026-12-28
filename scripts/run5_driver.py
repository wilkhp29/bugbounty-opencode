#!/usr/bin/env python3
"""Run 5 FASE 1 — real run ampliado (300 req / 20 min) + 2ª iteração (100 req).

Mede:
- hipótese por fonte, classe A/B, resultado, oracle/controle, identidade,
  impacto, reprodução
- findings confirmados (synthetic=false)
- 2ª iteração: memory/skips evitam repetir; RAG retrieval devolve padrões
  da 1ª iteração; métricas 1d comparativas.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop, RealExecutor

STATE = "/tmp/opencode/run5"
BASE = "http://localhost:3000"

# Todas as rotas descobertas no bundle (39 routes, /api e /rest).
routes = json.loads(Path("/tmp/opencode/routes5.json").read_text())

Path(STATE).mkdir(parents=True, exist_ok=True)

def fresh_world():
    return {
        "run_id": "run5-iter1",
        "iteration": 0,
        "requests_used": 0,
        "cost_usd": 0.0,
        "started_at": None,
        "routes": routes,
        "observations": [],
        "findings": [],
        "saturated": False,
        "stop_reason": None,
    }

(Path(STATE) / "world.json").write_text(json.dumps(fresh_world(), indent=2))

# Limpar anteriores do estado para medição limpa da run5.
for f in ("observations.jsonl", "findings.jsonl", "hypotheses.jsonl",
          "g-sources.json", "tool_guard.json", "registro.jsonl",
          "rag-local.jsonl", "rag-scores.json"):
    p = Path(STATE) / f
    if p.exists():
        p.unlink()

executor = RealExecutor(base_url=BASE, state_dir=STATE, tab="loop-iter1")

print("=== 1a. Loop 1ª iteração — 300 req / 1200s ===")
t0 = time.time()
s1 = run_loop(STATE, "run5-iter1",
              budget_requests=300, budget_seconds=1200,
              mode="BB", max_iterations=500,
              executor=executor, seed=7)
elapsed1 = time.time() - t0

print(json.dumps({k: s1[k] for k in
                  ("run_id", "iterations", "requests_used", "findings",
                   "observations", "stop_reason", "saturated", "domain",
                   "g_sources")}, indent=2))
print(f"elapsed1_s: {elapsed1:.1f}")

# Persist summary of iteration 1.
summary = {
    "iteration_1": {k: s1[k] for k in
                    ("iterations", "requests_used", "cost_usd", "findings",
                     "observations", "stop_reason", "saturated", "domain",
                     "g_sources")},
    "elapsed1_s": round(elapsed1, 1),
    "fetches_deliberados": executor.fetches_deliberados,
    "discovered_routes_200": executor.discovered_routes,
}
Path(STATE, "summary-iter1.json").write_text(json.dumps(summary, indent=2))
print("STATE/summary-iter1.json escrito.")
