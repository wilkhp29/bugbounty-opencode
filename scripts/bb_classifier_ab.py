#!/usr/bin/env python3
"""bb_classifier_ab — classify a hypothesis as complexity class A or B
(Run 2, FASE 1c).

A hypothesis is class A when BOTH:
  - oracle_observavel: a deterministic observable signal exists that would
    distinguish vulnerable from non-vulnerable behavior (status code diff,
    field presence, ordering, redirect, body marker).
  - superficie_triggerable: the probe surface is reachable from the allowed
    scope with the hypothesis's required inputs (method, params, headers)
    available in world.

B otherwise. In black-box mode a class B hypothesis gets budget_ok=False
(zero-budget: blocked-por-modo), unless a confirmation request is enough
(<=1 request). Class A without oracle or surface also gets <=1 request.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CLASSES = ("A", "B")


def _hypothesis_get(h: dict, key: str, default=None):
    v = h.get(key, default)
    return default if v is None else v


def classify(hypothesis: dict, world: dict, mode: str = "BB") -> dict:
    """Classify one hypothesis. Returns the Run-2 classification dict."""
    mode = mode.upper()
    if mode not in ("BB", "WB"):
        raise ValueError(f"mode must be BB or WB, got {mode!r}")

    # Public-by-design surfaces (catalog, captcha answer, public feedback)
    # are always class B: this work class must not consume BB budget or be
    # reported as an access-control candidate.
    public_by_design = bool(_hypothesis_get(hypothesis, "public_by_design", False))
    public_kind = str(_hypothesis_get(hypothesis, "public_kind", "")).lower()
    public_terms = ("catalog", "captcha", "public_feedback", "feedback_public",
                    "public-by-design", "public_by_design")
    if public_kind and any(term in public_kind for term in public_terms):
        public_by_design = True

    # --- oracle_observavel ---
    oracle = _hypothesis_get(hypothesis, "oracle_pos") or ""
    oracle_neg = _hypothesis_get(hypothesis, "oracle_neg") or ""
    oracle_observavel = bool(oracle.strip() and oracle_neg.strip())

    # --- superficie_triggerable ---
    method = (_hypothesis_get(hypothesis, "method") or "GET").upper()
    known_methods = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
    surface = _hypothesis_get(hypothesis, "probe_minimo") or ""
    route = _hypothesis_get(hypothesis, "route") or ""
    # Surface is triggerable when there is a concrete probe AND a route,
    # OR the hypothesis declares a surface field listing trigger means.
    surface_fields = _hypothesis_get(hypothesis, "surface_fields") or []
    superficie_triggerable = bool(
        (surface.strip() and route.strip())
        or (surface_fields and method in known_methods)
    )

    classe = "A" if (oracle_observavel and superficie_triggerable
                     and not public_by_design) else "B"

    # --- budget_ok ---
    # Fixed rule: Complex-B in BB is blocked-por-modo, ZERO budget.
    # Public-by-design is also B with zero budget: no candidate is emitted.
    if classe == "B" and mode == "BB":
        budget_ok = False
        max_requests = 0
        blocked_reason = ("public-by-design: no candidate/budget"
                          if public_by_design else "blocked-por-modo: class B in BB")
    else:
        budget_ok = True
        max_requests = None
        blocked_reason = None

    return {
        "oracle_observavel": oracle_observavel,
        "superficie_triggerable": superficie_triggerable,
        "classe": classe,
        "budget_ok": budget_ok,
        "mode": mode,
        "max_requests": max_requests,
        "public_by_design": public_by_design,
        "blocked_reason": blocked_reason,
        "reason": (
            "class A: observable oracle + triggerable surface + not public-by-design"
            if classe == "A" else
            ("class B: public-by-design" if public_by_design else
             "class B: " + ", ".join(
                 x for x, ok in (
                     ("missing observable oracle", oracle_observavel),
                     ("missing triggerable surface", superficie_triggerable),
                 ) if not ok
             ))
        ),
    }


def classify_batch(hypotheses: list[dict], world: dict,
                   mode: str = "BB") -> list[dict]:
    return [classify(h, world, mode) for h in hypotheses]


def main() -> int:
    ap = argparse.ArgumentParser(description="A/B complexity classifier")
    ap.add_argument("--hypothesis", help="inline hypothesis JSON")
    ap.add_argument("--hypotheses-file", help="JSONL file of hypotheses")
    ap.add_argument("--mode", default="BB", choices=["BB", "WB"])
    args = ap.parse_args()

    if args.hypothesis:
        h = json.loads(args.hypothesis)
        print(json.dumps(classify(h, {}, args.mode), indent=2))
    elif args.hypotheses_file:
        world = {}
        out = classify_batch(
            [json.loads(l) for l in
             Path(args.hypotheses_file).read_text().splitlines() if l.strip()],
            world, args.mode)
        print(json.dumps(out, indent=2))
    else:
        print(json.dumps(classify({}, {}, args.mode), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
