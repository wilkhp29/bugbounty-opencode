#!/usr/bin/env python3
"""run12_drivers.py — Run 12 separate scored, blind and targeted executions.

Design:
- Each mode uses its own state directory and fresh verified test-owned objects.
- Mutations are limited to fresh test-owned objects (feedback creation for the
  stored-XSS probe, cross-origin form target that creates objects only if the
  test itself succeeds); no pre-existing rows are modified or deleted.
- Rule mode is primary (provider stability criterion not met).
- Blind never consults /api/Challenges or the scoreboard until after the loop.
- Scored and targeted record scoreboard snapshots as measurement only.
- Findings are reconciled against the runtime-persisted evidence files.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop
from bb_evidence import (load_evidence, reclassify_without_evidence,
                         validate_evidence_record, verify_result_evidence)
from run8_engine import (AuthExecutor, browser_probe_actions,
                         engine_probe_actions, scoreboard_snapshot)
from run12_objects import object_bola_actions, provision_run12_objects

BASE = "http://localhost:3000"
RUNS_ROOT = Path("/tmp/opencode")
REPO_STATE = Path(__file__).resolve().parent.parent / "STATE"


def _dedupe(actions: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for a in actions:
        key = (a.get("route"), a.get("method"), a.get("fonte"),
               a.get("probe_kind"), a.get("identity"))
        if key in seen:
            continue
        seen.add(key)
        out.append(a)
    return out


def safe_engine_actions(routes: list[str], mapping: dict) -> list[dict]:
    """Only read-only engine probes plus browser oracles / object BOLA."""
    base = engine_probe_actions(routes, {})
    out = []
    for a in base:
        kind = str(a.get("probe_kind") or "")
        if a.get("method") == "GET" or kind.startswith("browser_"):
            out.append(a)
    out.extend(object_bola_actions(mapping))
    return _dedupe(out)


def targeted_extra_actions() -> list[dict]:
    """Additional scoreboard-guided read-only targets (targeted mode only)."""
    specs = [
        ("/rest/admin/application-version", "anon", "sensitive_data"),
        ("/rest/admin/application-configuration", "anon", "sensitive_data"),
        ("/api/Complaints", "A", "bola"),
        ("/api/Complaints", "anon", "bola"),
        ("/api/SecurityAnswers", "A", "sensitive_data"),
        ("/rest/order-history", "A", "sensitive_data"),
        ("/rest/wallet/balance", "A", "sensitive_data"),
        ("/rest/user/authentication-details/", "A", "sensitive_data"),
    ]
    return [{
        "route": route, "method": "GET", "identity": ident,
        "classe": "A", "limite": "default", "fonte": "targeted",
        "premissa_do_autor": f"scoreboard-guided check on {route}",
        "oracle_pos": "non-public data returned beyond caller role",
        "oracle_neg": "anonymous/control denied or public-by-design",
        "probe_minimo": f"GET {route} as {ident}",
        "probe_kind": kind,
        "impacto": "data exposure if differential/private data is proven",
        "control": "anon" if ident != "anon" else "A",
    } for route, ident, kind in specs]


def discover_blind_routes(ex: AuthExecutor) -> list[str]:
    """Blind runtime-only route discovery from the served JS bundle."""
    st, bundle = ex._http("/main.js", identity="anon")
    paths = sorted(set(re.findall(r"/(?:api|rest)/[A-Za-z0-9_\-/]*", bundle)))
    # Anti-overfit: never touch the scoreboard/challenge endpoint in-run.
    return [p for p in paths if p.rstrip("/") != "/api/Challenges"]


def reconcile_state(state_dir: Path) -> dict:
    """Validate every persisted evidence file and reconcile ledger rows."""
    ev_dir = state_dir / "evidence"
    evidence_files = sorted(ev_dir.glob("*.json")) if ev_dir.exists() else []
    valid = 0
    confirmed_ok = 0
    downgraded = 0
    by_verdict: dict[str, int] = {}
    for path in evidence_files:
        rec = load_evidence(path)
        if not isinstance(rec, dict):
            continue
        v = validate_evidence_record(rec)
        if v["valid"]:
            valid += 1
        if v["confirmed_ok"]:
            confirmed_ok += 1
        if rec.get("requested_verdict") == "confirmed" and rec.get("verdict") != "confirmed":
            downgraded += 1
        verdict = rec.get("verdict", "none")
        by_verdict[verdict] = by_verdict.get(verdict, 0) + 1

    findings_path = state_dir / "findings.jsonl"
    raw_findings = []
    if findings_path.exists():
        raw_findings = [json.loads(l) for l in findings_path.read_text().splitlines()
                        if l.strip()]
    reconciled = reclassify_without_evidence(raw_findings, state_dir)
    confirmed_rows = [f for f in reconciled if f.get("verdict") == "confirmed"]
    runtime_ok = 0
    for f in confirmed_rows:
        chk = verify_result_evidence(f, state_dir)
        if chk["valid"]:
            runtime_ok += 1
    candidates_path = state_dir / "candidates.jsonl"
    candidates = 0
    if candidates_path.exists():
        candidates = sum(1 for l in candidates_path.read_text().splitlines()
                         if l.strip())
    artifacts_dir = ev_dir / "artifacts"
    artifacts = sorted(artifacts_dir.glob("*")) if artifacts_dir.exists() else []
    observations_path = state_dir / "observations.jsonl"
    observations = 0
    if observations_path.exists():
        observations = sum(1 for l in observations_path.read_text().splitlines()
                           if l.strip())
    return {
        "evidence_files": len(evidence_files),
        "evidence_schema_valid": valid,
        "evidence_confirmed_ok": confirmed_ok,
        "evidence_downgraded_from_confirmed": downgraded,
        "evidence_by_verdict": by_verdict,
        "ledger_confirmed_rows": len(confirmed_rows),
        "ledger_confirmed_runtime_verified": runtime_ok,
        "ledger_reclassified_without_evidence": sum(
            1 for f in reconciled
            if f.get("evidence_reclassification", {}).get("reason")
            == "confirmed_without_runtime_evidence"),
        "candidates": candidates,
        "observations": observations,
        "browser_artifacts": len(artifacts),
        "confirmed_findings": [{
            "id": f.get("id"), "route": f.get("route"),
            "method": f.get("method"), "classe": f.get("classe"),
            "fonte": f.get("fonte"), "verdict": f.get("verdict"),
            "evidence_probe_id": f.get("evidence_probe_id"),
            "evidence_path": f.get("evidence_path"),
            "semantic_verdict": f.get("semantic_verdict"),
        } for f in confirmed_rows],
    }


def run_mode(mode: str, max_iter: int | None = None) -> dict:
    state_dir = RUNS_ROOT / f"run12-{mode}"
    import shutil
    if state_dir.exists():
        shutil.rmtree(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)

    run_id = f"run12-{mode}"
    ex = AuthExecutor(base_url=BASE, state_dir=state_dir, timeout=20,
                      run_id=run_id)
    ok_a, ok_b = ex.login("A"), ex.login("B")
    if not (ok_a and ok_b):
        raise SystemExit(f"login failed: A={ok_a} B={ok_b}")
    mapping = provision_run12_objects(ex, run_id)
    if mapping["blocked"]:
        # Unverified objects are never used; object_bola_actions only reads
        # verified IDs recorded in mapping["objects"].
        print(json.dumps({"mode": mode, "provision_blocked":
                          mapping["blocked"]}), flush=True)

    if mode == "blind":
        routes = discover_blind_routes(ex)
        before_sb = None
    else:
        routes = json.loads(Path("/tmp/opencode/routes5.json").read_text())
        before_sb = scoreboard_snapshot()

    actions = safe_engine_actions(routes, mapping)
    if mode == "targeted":
        actions = _dedupe(actions + targeted_extra_actions())

    world = {
        "run_id": run_id,
        "iteration": 0, "requests_used": 0, "cost_usd": 0.0,
        "started_at": None, "routes": routes, "observations": [],
        "findings": [], "saturated": False, "stop_reason": None,
        "test_owned": mapping.get("objects"),
        "engine_actions": actions,
        "mode": mode,
        "llm_mode": False,
        "blind_mode": mode == "blind",
        "ruled_mode_primary": "rule",
        "anti_overfit": ("No /api/Challenges consulted during generation/"
                         "confirmation." if mode == "blind" else None),
    }
    (state_dir / "world.json").write_text(json.dumps(world, indent=2))

    if max_iter is None:
        max_iter = len(actions) + 25
    t0 = time.time()
    summary = run_loop(
        state_dir, run_id,
        budget_requests=max(250, len(actions) * 4), budget_seconds=900,
        budget_cost_usd=2.0, mode="BB", max_iterations=max_iter,
        executor=ex, seed=12, llm_mode=False)
    elapsed = round(time.time() - t0, 1)
    ex.close_browser()

    recon = reconcile_state(state_dir)
    if mode == "blind":
        after_sb = scoreboard_snapshot()
    else:
        after_sb = scoreboard_snapshot()

    result = {
        "mode": mode,
        "run_id": run_id,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_s": elapsed,
        "login": {"A": ok_a, "B": ok_b},
        "user_ids": ex.user_ids,
        "test_objects": mapping,
        "routes_count": len(routes),
        "actions_planned": len(actions),
        "actions_by_source": {},
        "loop_summary": summary,
        "reconciliation": recon,
        "llm_mode": False,
        "provider_mode": "rule-primary",
        "scoreboard_before": (None if before_sb is None else {
            "total": before_sb.get("total"),
            "solved_count": before_sb.get("solved_count"),
            "solved_ids": sorted(before_sb.get("solved", {}).keys()),
        }),
        "scoreboard_after": {
            "total": after_sb.get("total"),
            "solved_count": after_sb.get("solved_count"),
            "solved_ids": sorted(after_sb.get("solved", {}).keys()),
        },
        "state_dir": str(state_dir),
    }
    for a in actions:
        src = a.get("fonte", "unknown")
        result["actions_by_source"][src] = result["actions_by_source"].get(src, 0) + 1

    out_path = state_dir / f"run12-{mode}-summary.json"
    out_path.write_text(json.dumps(result, indent=2))
    out_path.chmod(0o600)
    # Copy small summary into the deliverable STATE directory.
    (REPO_STATE / f"run12-{mode}-summary.json").write_text(
        json.dumps(result, indent=2))
    print(json.dumps(result, indent=2, default=str), flush=True)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True,
                    choices=["scored", "blind", "targeted"])
    ap.add_argument("--max-iter", type=int, default=None)
    args = ap.parse_args()
    run_mode(args.mode, args.max_iter)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
