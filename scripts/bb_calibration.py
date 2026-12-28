#!/usr/bin/env python3
"""bb_calibration — Run 5 FASE 2: G1–G4 prior calibration from real data.

Learns from a completed real run which author premises (G1), domain
invariants (G3), extracted intents (G2) and RAG patterns actually
rendered findings, and adjusts the priors used by the scorer:

  - premise that rendered a finding            -> prior x2
  - premise tested-negative valid (probe ran,
    invariant NOT violated => hypothesis refuted) -> prior x0.5
  - 5+ failures of the same premise within one
    domain                                    -> low_yield_no_domain
  - RAG patterns: update_score +1 (used in a finding) / -1
    (tested-negative valid)

The calibration table is persisted in
<state_dir>/calibration.json and applied by bb_loop on the next run.

Pure stdlib; testable offline with fixture ledgers.
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

# Run 5 FASE 2b constants.
FINDING_BOOST = 2.0
NEGATIVE_DECAY = 0.5
LOW_YIELD_THRESHOLD = 5
DEFAULT_PRIOR = 0.5


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines()
            if l.strip()]


def learn_from_run(state_dir: str | Path) -> dict:
    """Build a calibration table from a run's ledgers.

    Reads hypotheses.jsonl, observations.jsonl, findings.jsonl.
    Returns {entries: {key: {...}}, domain: str, built_at: ts}.

    key = fonte|premissa_do_autor (stable across routes).
    """
    state_dir = Path(state_dir)
    hyps = _read_jsonl(state_dir / "hypotheses.jsonl")
    obs = _read_jsonl(state_dir / "observations.jsonl")
    finds = _read_jsonl(state_dir / "findings.jsonl")

    finding_routes = {f["route"] for f in finds if f.get("route")}

    # Executed-for-real routes: observations with a real result marker.
    executed_routes: dict[str, list[str]] = defaultdict(list)
    for o in obs:
        ev = o.get("evidencia_sanitizada", "")
        if "->" in ev:  # real HTTP happened on this route
            executed_routes[o["endpoint"]].append(ev)

    entries: dict[str, dict] = {}
    failures_in_domain: dict[str, int] = defaultdict(int)

    for h in hyps:
        fonte = h.get("fonte", "matriz")
        premissa = h.get("premissa_do_autor", "")
        route = str(h.get("evidencia_origem", "")).replace("world:", "")
        domain = h.get("domain", "generic")
        key = f"{fonte}|{premissa}"

        if key not in entries:
            entries[key] = {
                "fonte": fonte, "premissa": premissa, "domain": domain,
                "findings": 0, "tested_negative": 0,
                "prior": DEFAULT_PRIOR, "multiplier": 1.0,
            }
        e = entries[key]

        if route in finding_routes:
            e["findings"] += 1
        elif route in executed_routes:
            e["tested_negative"] += 1
            failures_in_domain[f"{domain}|{premissa}"] += 1

    # Apply multipliers (FASE 2b rules).
    for e in entries.values():
        if e["findings"] > 0:
            e["multiplier"] = FINDING_BOOST
            e["prior"] = min(0.99, DEFAULT_PRIOR * FINDING_BOOST)
        elif e["tested_negative"] > 0:
            e["multiplier"] = NEGATIVE_DECAY
            e["prior"] = max(0.01, DEFAULT_PRIOR * NEGATIVE_DECAY)

    # low_yield_no_domain: 5+ failures of the same premise in one domain.
    for (dom_premissa, n) in failures_in_domain.items():
        if n >= LOW_YIELD_THRESHOLD:
            for e in entries.values():
                key_dp = f"{e['domain']}|{e['premissa']}"
                if key_dp == dom_premissa:
                    e["low_yield_no_domain"] = True
                    e["multiplier"] = 0.1
                    e["prior"] = 0.05

    table = {
        "entries": entries,
        "failures_in_domain": dict(failures_in_domain),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source_run": str(state_dir),
    }
    (state_dir / "calibration.json").write_text(
        json.dumps(table, indent=2, ensure_ascii=False))
    return table


def prior_for(table: dict | None, fonte: str, premissa: str,
              default: float = DEFAULT_PRIOR) -> float:
    """Return the calibrated prior for a (fonte, premissa) hypothesis."""
    if not table:
        return default
    e = table.get("entries", {}).get(f"{fonte}|{premissa}")
    if not e:
        return default
    return e.get("prior", default)


def rag_feedback(state_dir: str | Path, bridge) -> dict:
    """RAG update_score with real data (+1 finding / -1 tested-negative).

    bridge: RagBridge instance. Patterns derived from finding routes get
    +1; patterns from tested-negative routes get -1. Returns counts.
    """
    state_dir = Path(state_dir)
    finds = _read_jsonl(state_dir / "findings.jsonl")
    obs = _read_jsonl(state_dir / "observations.jsonl")
    finding_routes = {f["route"] for f in finds if f.get("route")}

    executed: dict[str, str] = {}
    for o in obs:
        if "->" in o.get("evidencia_sanitizada", ""):
            executed[o["endpoint"]] = o["evidencia_sanitizada"]

    plus, minus = 0, 0
    for pid, entry in list(bridge._scores.items()):
        route = entry.surface if entry.surface.startswith("/") else None
        # Pattern summaries contain the route; match on route substring.
        summary_route = next(
            (r for r in finding_routes | set(executed)
             if r in entry.summary), None)
        if summary_route is None:
            continue
        if summary_route in finding_routes:
            bridge.update_score(pid, +1)
            plus += 1
        elif summary_route in executed:
            bridge.update_score(pid, -1)
            bridge.mark_review(pid, "rejected")
            minus += 1
    return {"plus": plus, "minus": minus}


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="G1–G4 calibration")
    ap.add_argument("--state-dir", required=True)
    args = ap.parse_args()
    table = learn_from_run(args.state_dir)
    n = len(table["entries"])
    boosted = sum(1 for e in table["entries"].values()
                  if e["multiplier"] == FINDING_BOOST)
    decayed = sum(1 for e in table["entries"].values()
                  if e["multiplier"] == NEGATIVE_DECAY)
    low = sum(1 for e in table["entries"].values()
              if e.get("low_yield_no_domain"))
    print(json.dumps({
        "entries": n, "boosted_x2": boosted,
        "decayed_x0.5": decayed, "low_yield_no_domain": low,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
