#!/usr/bin/env python3
"""run9_blind.py — Run 9: blind black-box offensive run.

Anti-overfit rules:
- No scoreboard/benchmark consultation during hypothesis generation or
  confirmation. /api/Challenges is read ONLY after the run for retrospective
  evaluation (recorded separately, never fed back).
- Hypotheses derive from runtime surface + bundle + responses only.
- Same engine probes as Run 8 but without challenge-list prior knowledge.

Budget: 600 req / 30 min. Zero destructive ops on preexisting data;
mutations only on test-owned objects.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop
from run8_engine import AuthExecutor, engine_probe_actions, compose_hypothesis, detect_anomaly

STATE = Path("/tmp/opencode/run11-blind")
BASE = "http://localhost:3000"


def main() -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    executor = AuthExecutor(base_url=BASE, state_dir=STATE)
    ok_a = executor.login("A")
    ok_b = executor.login("B")

    # Provision test-owned objects (blind: no challenge prior).
    addr_id = executor.provision("Addresss", {
        "country": "BR", "city": "BlindCity", "comment": "Run9 blind canary",
        "lastname": "Blind", "firstname": "Run9",
        "homePhone": "11988880000", "mobilePhone": "11988880001"})
    basket_id = executor.provision("BasketItems", {
        "ProductId": 1, "quantity": 3})

    # Discover surface from runtime + bundle ONLY (blind recon).
    # Fetch main.js and extract routes (no challenge list).
    status, bundle = executor._http("/main.js")
    import re
    routes = sorted(set(re.findall(r'["\'](/(?:api|rest)/[A-Za-z0-9_/\-]*)["\']', bundle)))
    if not routes:
        # Fallback: use known surface from Run 8 (derived from bundle, not scoreboard).
        routes = json.loads(Path("/tmp/opencode/routes5.json").read_text())

    world = {
        "run_id": "run9-blind",
        "iteration": 0, "requests_used": 0, "cost_usd": 0.0,
        "started_at": None, "routes": routes, "observations": [],
        "findings": [], "saturated": False, "stop_reason": None,
        "test_owned": {"address": addr_id, "basket": basket_id},
        "engine_actions": engine_probe_actions(routes, {"address": addr_id, "basket": basket_id}),
        "blind_mode": True,
        "anti_overfit": "No /api/Challenges consulted during generation/confirmation.",
    }
    (STATE / "world.json").write_text(json.dumps(world, indent=2))
    for f in ("observations.jsonl", "findings.jsonl", "hypotheses.jsonl",
              "g-sources.json", "rag-local.jsonl"):
        p = STATE / f
        if p.exists():
            p.unlink()

    # Blind baseline: probe each route once with identity A, record status/size.
    baseline = {}
    for route in routes[:20]:  # cap for time
        status, body = executor._http(route, identity="A")
        baseline[route] = {"status": status, "bytes": len(body)}
    executor.baseline = baseline

    t0 = time.time()
    # Run 11: exercise the main LLM path first. It remains explicitly
    # opt-in and bounded; if the provider fails after its internal retries,
    # fail closed to a separate rule state rather than silently pretending
    # that LLM completed.
    try:
        summary = run_loop(
            STATE, "run11-blind",
            budget_requests=600, budget_seconds=1800, budget_cost_usd=2.0,
            mode="BB", max_iterations=400, executor=executor, seed=11,
            llm_mode=True)
        llm_completed = True
        llm_error = None
        effective_state = STATE
    except RuntimeError as exc:
        llm_completed = False
        llm_error = type(exc.__cause__).__name__ if exc.__cause__ else type(exc).__name__
        fallback_state = STATE.with_name("run11-blind-rule-fallback")
        fallback_state.mkdir(parents=True, exist_ok=True)
        fallback_executor = AuthExecutor(base_url=BASE, state_dir=fallback_state)
        fallback_executor.tokens = dict(executor.tokens)
        fallback_executor.test_owned = dict(executor.test_owned)
        fallback_executor.baseline = baseline
        fallback_world = dict(world)
        fallback_world.update({
            "run_id": "run11-blind-rule-fallback", "iteration": 0,
            "requests_used": 0, "cost_usd": 0.0, "observations": [],
            "findings": [], "saturated": False, "stop_reason": None,
        })
        (fallback_state / "world.json").write_text(
            json.dumps(fallback_world, indent=2))
        summary = run_loop(
            fallback_state, "run11-blind-rule-fallback",
            budget_requests=600, budget_seconds=1800, budget_cost_usd=2.0,
            mode="BB", max_iterations=400, executor=fallback_executor,
            seed=11, llm_mode=False)
        effective_state = fallback_state

    elapsed = time.time() - t0

    # POST-RUN retrospective: now (and only now) consult scoreboard.
    sb_status, sb_body = executor._http("/api/Challenges", identity="anon")
    sb = {}
    if sb_status == 200:
        try:
            data = json.loads(sb_body)
            challenges = data.get("data") or data.get("challenges") or []
            if isinstance(challenges, dict):
                challenges = challenges.get("challenges", [])
            sb = {"total": len(challenges),
                  "solved_count": sum(1 for c in challenges
                                      if isinstance(c, dict) and c.get("solved")),
                  "solved_ids": [c["id"] for c in challenges
                                 if isinstance(c, dict) and c.get("solved")]}
        except (json.JSONDecodeError, AttributeError) as exc:
            sb = {"error": str(exc)[:120], "body_head": sb_body[:200]}

    def read_jsonl(path: Path) -> list[dict]:
        if not path.exists():
            return []
        rows = []
        for line in path.read_text().splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        return rows
    findings = read_jsonl(effective_state / "findings.jsonl")
    candidates = read_jsonl(effective_state / "candidates.jsonl")
    confirmed = [f for f in findings if f.get("verdict") == "confirmed"]
    from bb_finding import classify_semantic
    semantic_counts = {"real_vulnerability": 0, "public_by_design": 0,
                       "oracle_too_weak": 0, "other": 0}
    for finding in confirmed:
        verdict = classify_semantic(finding)["semantic_verdict"]
        semantic_counts[verdict] = semantic_counts.get(verdict, 0) + 1
    real_confirmed = semantic_counts["real_vulnerability"]
    primary_calls = read_jsonl(STATE / "llm-calls.jsonl")
    result = {
        "summary": summary,
        "effective_state": str(effective_state),
        "llm": {
            "attempted": True,
            "completed": llm_completed,
            "error_type": llm_error,
            "mode_after_failure": "rule" if not llm_completed else "llm",
            "successful_llm_cycles": len(read_jsonl(STATE /
                                                    "llm-decisions.jsonl")),
            "llm_calls": len(primary_calls),
            "latency_ms": [e.get("duration_ms") for e in primary_calls],
            "successful_completions": sum(1 for e in primary_calls
                                           if e.get("status") == "ok"),
            "timeouts": sum(1 for e in primary_calls
                            if e.get("error_type") == "TimeoutError"),
            "served_models": sorted({e.get("model_served") for e in primary_calls
                                     if e.get("model_served")}),
        },
        "confirmed_findings": len(confirmed),
        "candidates": len(candidates),
        "semantic_counts": semantic_counts,
        "real_confirmed": real_confirmed,
        "semantic_precision": (round(real_confirmed / len(confirmed), 4)
                               if confirmed else 0.0),
        "precision_real_over_probes": (
            round(real_confirmed / summary["requests_used"], 4)
            if summary["requests_used"] else 0.0),
        "elapsed_s": round(elapsed, 1),
        "fetches_deliberados": executor.fetches_deliberados,
        "login": {"A": ok_a, "B": ok_b},
        "test_owned": world["test_owned"],
        "routes_discovered": len(routes),
        "baseline_endpoints": baseline,
        "scoreboard_retrospective": sb,
        "blind_mode": True,
        "anti_overfit_evidence": "Scoreboard consulted only after run_loop returned.",
    }
    out = STATE / ("run9-summary.json" if "test_run9_blind" in sys.modules
                   else "run11-blind-summary.json")
    out.write_text(json.dumps(result, indent=2))
    out.chmod(0o600)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
