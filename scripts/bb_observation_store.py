#!/usr/bin/env python3
"""bb_observation_store — STATE/observations.jsonl append-only store
(Run 2, FASE 1h).

Schema per line:
  {id, timestamp_utc, source, endpoint, method,
   evidencia_sanitizada, ref_blob, confidence}

Separate from findings: observations are raw sanitized evidence; a
finding is a promoted, oracle-backed conclusion. Append-only: never
rewrite past lines.
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def append_observation(state_dir: str | Path, *, source: str,
                       endpoint: str, method: str = "GET",
                       evidencia_sanitizada: str = "",
                       ref_blob: str | None = None,
                       confidence: float = 0.5,
                       obs_id: str | None = None) -> dict:
    """Append one observation. Returns the stored row."""
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    row = {
        "id": obs_id or f"obs-{uuid.uuid4().hex[:12]}",
        "timestamp_utc": _now_utc(),
        "source": source,
        "endpoint": endpoint,
        "method": method.upper(),
        "evidencia_sanitizada": evidencia_sanitizada,
        "ref_blob": ref_blob,
        "confidence": confidence,
    }
    path = state_dir / "observations.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return row


def read_observations(state_dir: str | Path) -> list[dict]:
    path = Path(state_dir) / "observations.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def count_observations(state_dir: str | Path) -> int:
    return len(read_observations(state_dir))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="observation store (JSONL)")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--count", action="store_true")
    args = ap.parse_args()
    if args.count:
        print(json.dumps({"count": count_observations(args.state_dir)}))
    else:
        print(json.dumps(read_observations(args.state_dir), indent=2))
