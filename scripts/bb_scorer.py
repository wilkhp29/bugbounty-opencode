#!/usr/bin/env python3
"""bb_scorer — priority score for hypothesis ranking (Run 2, FASE 1f).

score = P(vuln|features) x impacto(1..5) x 1/max(1,custo)
        x novelty_bonus x curiosity_ucb

curiosity_ucb = sqrt(log(N) / n_classe)

where:
  P(vuln|features)  prior from feature weights (declared per hypothesis,
                    default 0.5; bumped by G1/G2 sources in bb_loop).
  impacto           1..5 integer impact estimate.
  custo             estimated request cost (>=1).
  novelty_bonus     1.0 if seen before, 1.3 if novel (no match in memory).
  curiosity_ucb     sqrt(log(total_tried) / tried_in_class), floor 1.0
                    when class never tried (avoids div-by-zero; untried
                    classes get max exploration).

The scorer is pure and deterministic given the same inputs.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def p_vuln(hypothesis: dict) -> float:
    """Prior probability from declared features; default 0.5."""
    v = hypothesis.get("p_vuln", hypothesis.get("prior", 0.5))
    try:
        p = float(v)
    except (TypeError, ValueError):
        return 0.5
    return max(0.01, min(0.99, p))


def impacto(hypothesis: dict) -> int:
    v = hypothesis.get("impacto", hypothesis.get("impact", 3))
    try:
        i = int(v)
    except (TypeError, ValueError):
        return 3
    return max(1, min(5, i))


def custo(hypothesis: dict) -> int:
    v = hypothesis.get("custo", hypothesis.get("cost", 1))
    try:
        c = int(v)
    except (TypeError, ValueError):
        return 1
    return max(1, c)


def novelty_bonus(novel: bool) -> float:
    return 1.3 if novel else 1.0


def curiosity_ucb(total_tried: int, tried_in_class: int) -> float:
    """UCB exploration term. Untried class -> max exploration (sqrt(log N))."""
    n = max(1, total_tried)
    if tried_in_class <= 0:
        return math.sqrt(math.log(n + 1))
    return math.sqrt(math.log(n) / tried_in_class) if total_tried > 1 else 1.0


def score(hypothesis: dict, *, novel: bool = False,
          total_tried: int = 1, tried_in_class: int = 0) -> dict:
    """Full score computation. Returns {score, components}."""
    pv = p_vuln(hypothesis)
    imp = impacto(hypothesis)
    cst = custo(hypothesis)
    nb = novelty_bonus(novel)
    ucb = curiosity_ucb(total_tried, tried_in_class)
    total = pv * imp * (1.0 / max(1, cst)) * nb * ucb
    return {
        "score": round(total, 4),
        "components": {
            "p_vuln": pv, "impacto": imp, "custo": cst,
            "novelty_bonus": nb, "curiosity_ucb": round(ucb, 4),
        },
    }


def rank(hypotheses: list[dict], *, novelty_map: dict[str, bool] | None = None,
         total_tried: int = 1, tried_by_class: dict[str, int] | None = None
         ) -> list[dict]:
    """Rank hypotheses by score descending. Ties keep input order (stable)."""
    novelty_map = novelty_map or {}
    tried_by_class = tried_by_class or {}
    out = []
    for h in hypotheses:
        s = score(h, novel=novelty_map.get(h.get("id", ""), False),
                  total_tried=total_tried,
                  tried_in_class=tried_by_class.get(h.get("classe", "A"), 0))
        out.append({"id": h.get("id"), **s})
    out.sort(key=lambda r: r["score"], reverse=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="hypothesis scorer with UCB")
    ap.add_argument("--hypotheses", help="JSONL file")
    ap.add_argument("--hypothesis", help="inline JSON")
    ap.add_argument("--total-tried", type=int, default=1)
    ap.add_argument("--tried-by-class", help="JSON {class: count}")
    args = ap.parse_args()

    tried_by_class = json.loads(args.tried_by_class) if args.tried_by_class else {}
    if args.hypothesis:
        h = json.loads(args.hypothesis)
        print(json.dumps(score(h, total_tried=args.total_tried), indent=2))
    elif args.hypotheses:
        hs = [json.loads(l) for l in
              Path(args.hypotheses).read_text().splitlines() if l.strip()]
        print(json.dumps(rank(hs, total_tried=args.total_tried,
                              tried_by_class=tried_by_class), indent=2))
    else:
        print(json.dumps(score({}), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
