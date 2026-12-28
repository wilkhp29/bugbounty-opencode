#!/usr/bin/env python3
"""Run 4 FASE 5 — first real traffic against the lab (localhost:3000).

Seeds the world with the real routes discovered from main.js, runs the
loop with the RealExecutor (HTTP via gate), tracks real requests
(method, endpoint, status, size), repeat_guard_disparados, and the
findings. Writes a JSON summary to STATE for the run4-report.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import run_loop, RealExecutor

STATE = "/tmp/opencode/run4-real2"
BASE = "http://localhost:3000"

# Real routes discovered from the lab's main.js bundle.
REAL_ROUTES = [
    "/api/Products",      # public catalog (200)
    "/api/Users",         # auth required (401 without token)
    "/api/BasketItems",   # auth required (401 without token)
    "/api/Quantitys",     # product quantities
    "/api/Cards",         # payment cards
    "/api/Feedbacks",     # user feedback
    "/api/Complaints",    # user complaints
    "/api/Challenges",    # gamification
    "/api/Hints",         # hints
    "/api/SecurityQuestions",  # security Q&A
    "/api/Addresss",      # addresses
    "/api/Deliverys",     # deliveries
    "/api/Recycles",      # recycle bin
]

Path(STATE).mkdir(parents=True, exist_ok=True)

# Seed the world with real routes.
world_path = Path(STATE) / "world.json"
world = {
    "run_id": "run4-real2",
    "iteration": 0,
    "requests_used": 0,
    "cost_usd": 0.0,
    "started_at": None,
    "routes": REAL_ROUTES,
    "observations": [],
    "findings": [],
    "saturated": False,
    "stop_reason": None,
}
world_path.write_text(json.dumps(world, indent=2))

executor = RealExecutor(base_url=BASE, state_dir=STATE, tab="loop-real2")

t0 = time.time()
summary = run_loop(STATE, "run4-real2",
                   budget_requests=50, budget_seconds=600,
                   mode="BB", max_iterations=50,
                   executor=executor, seed=7)
elapsed = time.time() - t0

# Collect the real requests made (from observations).
obs_path = Path(STATE) / "observations.jsonl"
obs = [json.loads(l) for l in obs_path.read_text().splitlines()
       if l.strip()] if obs_path.exists() else []

real_requests = [o for o in obs if "->" in o["evidencia_sanitizada"]]
guard_blocked = [o for o in obs if "gate" in o["evidencia_sanitizada"]]

result = {
    "summary": summary,
    "elapsed_s": round(elapsed, 1),
    "real_http_requests": len(real_requests),
    "guard_blocked": len(guard_blocked),
    "fetches_deliberados": executor.fetches_deliberados,
    "discovered_routes": executor.discovered_routes,
    "requests_detail": [
        {"endpoint": o["endpoint"], "method": o["method"],
         "evidencia": o["evidencia_sanitizada"]}
        for o in obs
    ],
}

print(json.dumps(result, indent=2, ensure_ascii=False))
Path(STATE, "real-run-summary.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False))
