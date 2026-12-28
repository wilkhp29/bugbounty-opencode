#!/usr/bin/env python3
"""run10_scored.py — Run 10 FASE 3: scored execution with the new
differential finding logic and all engines wired.

- Budget 600 req / 30 min; 0 destructive ops on preexisting data;
  mutations only on test-owned objects.
- Engines: matriz autenticada, differential A/B, mass assignment,
  BOLA/IDOR, business logic, race, compose, anomaly, RAG source,
  G1/G2 (LLM with hybrid fallback), payload library, browser DOM check.
- Each probe passes through confirm_differential; only confirmed enters
  findings.jsonl; candidate/fp/blocked recorded separately.
- Scoreboard consulted after each batch (measurement only).
- 2nd iteration (150 req) with memory/skips + RAG.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop
from run8_engine import AuthExecutor, engine_probe_actions, scoreboard_snapshot

STATE = Path("/tmp/opencode/run10-scored")
BASE = "http://localhost:3000"


def main() -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    executor = AuthExecutor(base_url=BASE, state_dir=STATE)
    ok_a = executor.login("A")
    ok_b = executor.login("B")

    # Test-owned objects (mutations only touch these).
    addr_id = executor.provision("Addresss", {
        "country": "BR", "city": "ScoredCity", "comment": "Run10 scored canary",
        "lastname": "Scored", "firstname": "Run10",
        "homePhone": "11977770000", "mobilePhone": "11977770001"})
    basket_id = executor.provision("BasketItems", {
        "ProductId": 1, "quantity": 2})

    routes = json.loads(Path("/tmp/opencode/routes5.json").read_text())
    world = {
        "run_id": "run10-scored",
        "iteration": 0, "requests_used": 0, "cost_usd": 0.0,
        "started_at": None, "routes": routes, "observations": [],
        "findings": [], "saturated": False, "stop_reason": None,
        "test_owned": {"address": addr_id, "basket": basket_id},
        "engine_actions": engine_probe_actions(routes, {"address": addr_id,
                                                         "basket": basket_id}),
    }
    (STATE / "world.json").write_text(json.dumps(world, indent=2))
    for f in ("observations.jsonl", "findings.jsonl", "candidates.jsonl",
              "hypotheses.jsonl", "g-sources.json", "rag-local.jsonl",
              "rag-scores.json", "memory.json"):
        p = STATE / f
        if p.exists():
            p.unlink()

    # FASE 2c: before snapshot.
    before = scoreboard_snapshot()
    (STATE.parent.parent / "opencode" / "run10-benchmark-before.json").parent.mkdir(
        parents=True, exist_ok=True)
    Path("/tmp/opencode/run10-benchmark-before.json").write_text(
        json.dumps(before, indent=2))

    # Iteration 1: 600 req / 30 min.
    t0 = time.time()
    try:
        s1 = run_loop(
            STATE, "run10-scored",
            budget_requests=600, budget_seconds=1800, budget_cost_usd=2.0,
            mode="BB", max_iterations=400, executor=executor, seed=11,
            llm_mode=True)
        llm_failed = False
    except RuntimeError as exc:
        # Run 11: LLM is attempted on the primary path. On timeout/schema
        # failure, fail-closed for that decision cycle, then continue in a
        # separately declared rule fallback state (hybrid mode).
        llm_failed = True
        llm_error = type(exc.__cause__).__name__ if exc.__cause__ else type(exc).__name__
        fallback_state = STATE.with_name("run11-scored-rule-fallback")
        fallback_state.mkdir(parents=True, exist_ok=True)
        fallback_executor = AuthExecutor(base_url=BASE, state_dir=fallback_state)
        fallback_executor.tokens = dict(executor.tokens)
        fallback_executor.test_owned = dict(executor.test_owned)
        fallback_world = {
            "run_id": "run11-scored-rule-fallback", "iteration": 0,
            "requests_used": 0, "cost_usd": 0.0, "started_at": None,
            "routes": routes, "observations": [], "findings": [],
            "saturated": False, "stop_reason": None,
            "test_owned": {"address": addr_id, "basket": basket_id},
            "engine_actions": engine_probe_actions(routes,
                {"address": addr_id, "basket": basket_id}),
        }
        (fallback_state / "world.json").write_text(json.dumps(fallback_world, indent=2))
        s1 = run_loop(
            fallback_state, "run11-scored-rule-fallback",
            budget_requests=600, budget_seconds=1800, budget_cost_usd=2.0,
            mode="BB", max_iterations=400, executor=fallback_executor,
            seed=11, llm_mode=False)
        llm_fallback_summary = {"failed": True, "error_type": llm_error,
                                "served_model": getattr(executor, "served_model", None),
                                "fallback_mode": "rule"}
    elapsed1 = time.time() - t0

    # FASE 3d: scoreboard after batch (measurement only).
    after1 = scoreboard_snapshot()

    # Use the state that actually completed iteration 1. This is the LLM
    # state if it completed, otherwise the explicitly declared rule-only
    # fallback. Do not retry the already-failed LLM path in iteration 2.
    effective_state = fallback_state if llm_failed else STATE
    world2_path = effective_state / "world.json"
    world2 = json.loads(world2_path.read_text())
    world2["run_id"] = f"{world2['run_id']}-iter2"
    world2["saturated"] = False
    world2["stop_reason"] = None
    world2_path.write_text(json.dumps(world2, indent=2))
    t1 = time.time()
    s2 = run_loop(
        effective_state, f"{world2['run_id']}-iter2",
        budget_requests=150, budget_seconds=600, budget_cost_usd=1.0,
        mode="BB", max_iterations=200, executor=executor, seed=11,
        llm_mode=False)  # declared fallback: avoid repeating LLM failure
    elapsed2 = time.time() - t1
    after2 = scoreboard_snapshot()

    # Collect ledgers.
    def read_jsonl(p):
        rows = []
        if p.exists():
            for line in p.read_text().splitlines():
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        return rows

    findings = read_jsonl(effective_state / "findings.jsonl")
    candidates = read_jsonl(effective_state / "candidates.jsonl")
    confirmed = [f for f in findings if f.get("verdict") == "confirmed"]
    total_probes = s1["requests_used"] + s2["requests_used"]
    from bb_finding import classify_semantic
    semantic_counts = {"real_vulnerability": 0, "public_by_design": 0,
                       "oracle_too_weak": 0, "other": 0}
    for finding in confirmed:
        verdict = classify_semantic(finding)["semantic_verdict"]
        semantic_counts[verdict] = semantic_counts.get(verdict, 0) + 1
    real_confirmed = semantic_counts["real_vulnerability"]
    primary_llm_calls = read_jsonl(STATE / "llm-calls.jsonl")
    result = {
        "llm": {
            "attempted": True,
            "completed": not llm_failed,
            "error_type": locals().get("llm_error"),
            "served_model": json.loads((STATE / "world.json").read_text()).get(
                "llm_served_model"),
            "mode_after_failure": "rule" if llm_failed else "llm",
            "iterations_1": s1.get("iterations"),
            "successful_llm_cycles": len(read_jsonl(STATE / "llm-decisions.jsonl")),
            "llm_calls": len(primary_llm_calls),
            "llm_call_events": primary_llm_calls,
            "latency_ms": [e.get("duration_ms") for e in primary_llm_calls],
            "successful_completions": sum(1 for e in primary_llm_calls
                                           if e.get("status") == "ok"),
            "timeouts": sum(1 for e in primary_llm_calls
                            if e.get("error_type") == "TimeoutError"),
        },
        "effective_state": str(effective_state),
        "iter1": {k: s1[k] for k in ("iterations", "requests_used",
                                     "findings", "observations",
                                     "stop_reason", "g_sources")},
        "iter1_elapsed_s": round(elapsed1, 1),
        "iter2": {k: s2[k] for k in ("iterations", "requests_used",
                                     "findings", "observations",
                                     "stop_reason", "g_sources")},
        "iter2_elapsed_s": round(elapsed2, 1),
        "login": {"A": ok_a, "B": ok_b},
        "test_owned": world["test_owned"],
        "scoreboard_before": {k: before.get(k) for k in
                              ("total", "solved_count")},
        "scoreboard_after_iter1": {k: after1.get(k) for k in
                                   ("total", "solved_count")},
        "scoreboard_after_iter2": {k: after2.get(k) for k in
                                   ("total", "solved_count")},
        "newly_solved": sorted(
            set(after2.get("solved", {})) - set(before.get("solved", {})))
            if "solved" in after2 and "solved" in before else [],
        "confirmed_findings": len(confirmed),
        "semantic_counts": semantic_counts,
        "real_confirmed": real_confirmed,
        "semantic_precision": (round(real_confirmed / len(confirmed), 4)
                               if confirmed else 0.0),
        "candidates": len(candidates),
        "total_probes": total_probes,
        "precision_confirmed_over_probes": (
            round(len(confirmed) / total_probes, 4) if total_probes else 0),
        "precision_real_over_probes": (
            round(real_confirmed / total_probes, 4) if total_probes else 0),
        "rag_hits_iter2": world2.get("rag_hits_last_cycle"),
    }
    out = STATE / "run10-summary.json"
    out.write_text(json.dumps(result, indent=2))
    out.chmod(0o600)
    Path("/tmp/opencode/run10-benchmark-after.json").write_text(
        json.dumps(after2, indent=2))
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
