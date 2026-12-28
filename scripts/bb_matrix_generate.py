#!/usr/bin/env python3
"""bb_matrix_generate — build the route x method x class x limit queue from
world (not from the prompt). Run 2, FASE 1d.

Each action in the queue is:
    {route, method, classe, limite}

Dedup key: route + method + classe + limite. The full queue is retained
(no silent truncation); callers may budget-slice downstream.

Route extraction rules from world:
  - world["routes"]: explicit list of route strings, or
  - world["endpoints"]: list of {path, methods?} dicts, or
  - world["observations"] entries contribute their endpoint field.

Methods default to GET if not declared. Classes default to ["A", "B"].
Limits default to ["default", "boundary", "negative"].
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

DEFAULT_METHODS = ["GET"]
DEFAULT_CLASSES = ["A", "B"]
DEFAULT_LIMITS = ["default", "boundary", "negative"]


def _iter_routes(world: dict):
    """Yield (route, methods) pairs from whatever shape world has."""
    for r in world.get("routes", []) or []:
        if isinstance(r, str):
            yield r, None
        elif isinstance(r, dict):
            yield r.get("path") or r.get("route"), r.get("methods")
    for e in world.get("endpoints", []) or []:
        if isinstance(e, str):
            yield e, None
        elif isinstance(e, dict):
            yield e.get("path") or e.get("route"), e.get("methods")
    for o in world.get("observations", []) or []:
        ep = o.get("endpoint") if isinstance(o, dict) else None
        if ep:
            yield ep, None


def generate_matrix(world: dict,
                    methods: list[str] | None = None,
                    classes: list[str] | None = None,
                    limits: list[str] | None = None) -> list[dict]:
    """Generate the deduplicated route x method x class x limit queue."""
    methods = methods or DEFAULT_METHODS
    classes = classes or DEFAULT_CLASSES
    limits = limits or DEFAULT_LIMITS

    seen: set[tuple] = set()
    queue: list[dict] = []
    for route, per_route_methods in _iter_routes(world):
        if not route or not isinstance(route, str):
            continue
        route_methods = [m.upper() for m in (per_route_methods or methods)]
        for method, classe, limite in itertools.product(
                route_methods, classes, limits):
            key = (route, method, classe, limite)
            if key in seen:
                continue
            seen.add(key)
            queue.append({
                "route": route, "method": method,
                "classe": classe, "limite": limite,
            })
    return queue


def main() -> int:
    ap = argparse.ArgumentParser(description="queue generator from world")
    ap.add_argument("--world", required=True, help="world.json path")
    ap.add_argument("--methods", help="comma-separated methods")
    ap.add_argument("--classes", help="comma-separated classes")
    ap.add_argument("--limits", help="comma-separated limits")
    args = ap.parse_args()

    world = json.loads(Path(args.world).read_text())
    methods = args.methods.split(",") if args.methods else None
    classes = args.classes.split(",") if args.classes else None
    limits = args.limits.split(",") if args.limits else None

    queue = generate_matrix(world, methods, classes, limits)
    print(json.dumps({"total": len(queue), "queue": queue}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
