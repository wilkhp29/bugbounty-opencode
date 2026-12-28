#!/usr/bin/env python3
"""run8_llm_accept.py — Run 8 FASE 1: 3 LLM decision cycles with watchdog.

Seeds a real authenticated world (logs in canary1/canary2 once, tokens stay
in memory only), then invokes run_loop 3 times with llm_mode=True and a
60s total watchdog. Records served model, context tokens before/after,
compaction events, and top-5 RAG delivery per cycle.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop, SyntheticExecutor

STATE = Path("/tmp/opencode/run8-accept")
BASE = "http://localhost:3000"
CANARY_A = {"email": "run8a@test.local", "password": "Run8!CanaryA2026"}
CANARY_B = {"email": "run8b@test.local", "password": "Run8!CanaryB2026"}


def api(path, method="GET", data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method,
                                 headers={"Content-Type": "application/json",
                                          **(headers or {})})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode() or "{}")


def register_and_login(alias):
    email, password = alias["email"], alias["password"]
    # Register first (test-owned object); if account already exists, log in.
    try:
        status, _ = api("/api/Users", "POST", {
            "email": email, "password": password,
            "passwordRepeat": password,
            "repeatPassword": password,
            "repeatedPassword": password,
        })
    except urllib.error.HTTPError as exc:
        status = exc.code
    # Login (works whether we just registered or reused an existing account).
    status, body = api("/rest/user/login", "POST",
                       {"email": email, "password": password})
    return body["authentication"]["token"]


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    # Seed world with real lab routes (discovered from bundle in run 5).
    routes = json.loads(Path("/tmp/opencode/routes5.json").read_text())
    world = {
        "run_id": "run8-accept",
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
    (STATE / "world.json").write_text(json.dumps(world, indent=2))

    import urllib.error
    # Identity check (tokens in memory only, never written).
    token_a = register_and_login(CANARY_A)
    whoami_req = urllib.request.Request(
        BASE + "/rest/user/whoami",
        headers={"Cookie": f"token={token_a}"})
    with urllib.request.urlopen(whoami_req, timeout=10) as resp:
        who = json.loads(resp.read().decode())
    identity_ok = bool(who.get("user", {}).get("email"))

    results = []
    t0 = time.time()
    for cycle in range(3):
        remaining = 240 - (time.time() - t0)
        if remaining <= 0:
            results.append({"cycle": cycle + 1, "status": "watchdog_expired"})
            break
        try:
            summary = run_loop(
                STATE, f"run8-accept-c{cycle+1}",
                budget_requests=2, budget_seconds=int(min(remaining, 90)),
                budget_cost_usd=1.0, mode="BB", max_iterations=2,
                executor=SyntheticExecutor(seed=42 + cycle),
                llm_mode=True)
            results.append({
                "cycle": cycle + 1,
                "status": "ok",
                "iterations": summary["iterations"],
                "llm_served_model": summary.get("llm_served_model"),
                "g_sources": summary.get("g_sources"),
            })
        except Exception as exc:
            results.append({
                "cycle": cycle + 1,
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": str(exc)[:300],
            })
            break

    elapsed = time.time() - t0
    # Collect evidence from ledgers (tolerate malformed lines).
    def read_jsonl(path):
        rows = []
        if path.exists():
            for line in path.read_text().splitlines():
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    rows.append({"_parse_error": line[:200]})
        return rows

    decisions = read_jsonl(STATE / "llm-decisions.jsonl")
    compactions = read_jsonl(STATE / "context-compactions.jsonl")
    calls = read_jsonl(STATE / "llm-calls.jsonl")

    evidence = {
        "identity_ok": identity_ok,
        "elapsed_s": round(elapsed, 1),
        "cycles": results,
        "llm_decisions": decisions,
        "compactions": compactions,
        "llm_calls": calls,
        "served_model": (calls[-1].get("model_served") if calls else None),
    }
    out = STATE / "llm-acceptance-evidence.json"
    out.write_text(json.dumps(evidence, indent=2))
    out.chmod(0o600)
    print(json.dumps(evidence, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
