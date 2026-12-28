#!/usr/bin/env python3
"""Reserve stable IDs for a coverage lane before spawning analysis subagents.

Usage:
  BB_STATE_DIR="$state_dir" python3 scripts/bb_reserve_ids.py --lane AUTH --hypotheses 3 --candidates 5

Persists the reservation as JSON under BB_STATE_DIR, one file per lane
(e.g. <state_dir>/reservations/AUTH.json), with private permissions (0600), then
prints the same JSON object so the caller can pass explicit IDs to each agent
instead of letting agents invent them. The printed JSON includes the persisted
file path and a read-back verification flag so the caller can confirm the write.

Existing reservations in the same file are preserved (append new IDs, never
regenerate old ones) so repeated calls grow a stable lane registry. On a read or
write failure the tool prints a JSON error object to stdout and exits non-zero.
"""
import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

LANES = {"AUTH", "BL", "EXP"}


def _reserve_file(state_dir: Path, lane: str) -> Path:
    return state_dir / "reservations" / f"{lane}.json"


def _load_existing(path: Path):
    if not path.exists():
        return {"lane": path.stem, "hypothesis_ids": [], "candidate_ids": [], "reservations": []}
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return {"lane": path.stem, "hypothesis_ids": [], "candidate_ids": [], "reservations": []}
    data.setdefault("hypothesis_ids", [])
    data.setdefault("candidate_ids", [])
    data.setdefault("reservations", [])
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="Reserve IDs for a Dany coverage lane")
    parser.add_argument("--lane", required=True, choices=sorted(LANES),
                        help="Coverage lane: AUTH (auth/session/authorization), BL (input/output/workflow/business logic), EXP (files/API/config/version)")
    parser.add_argument("--hypotheses", type=int, default=0, help="Number of hypothesis IDs to reserve")
    parser.add_argument("--candidates", type=int, default=0, help="Number of candidate IDs to reserve")
    args = parser.parse_args()

    state_dir = Path(os.environ.get("BB_STATE_DIR", "."))
    if not state_dir.is_dir():
        print(json.dumps({"status": "invalid", "reason": "BB_STATE_DIR not found",
                          "path": str(state_dir)}))
        return 2

    path = _reserve_file(state_dir, args.lane)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = _load_existing(path)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_hypotheses = [f"hyp-{args.lane.lower()}-{uuid.uuid4().hex[:8]}" for _ in range(max(0, args.hypotheses))]
    new_candidates = [f"cand-{args.lane.lower()}-{uuid.uuid4().hex[:8]}" for _ in range(max(0, args.candidates))]

    record = {"lane": args.lane, "reserved_at": now,
              "hypotheses": new_hypotheses, "candidates": new_candidates}

    existing["hypothesis_ids"].extend(new_hypotheses)
    existing["candidate_ids"].extend(new_candidates)
    existing["reservations"].append(record)

    payload = {
        "lane": args.lane,
        "state_dir": str(state_dir),
        "reservation_file": str(path),
        "hypothesis_ids": new_hypotheses,
        "candidate_ids": new_candidates,
        "counts": {"hypotheses": len(new_hypotheses), "candidates": len(new_candidates),
                   "total_hypotheses": len(existing["hypothesis_ids"]),
                   "total_candidates": len(existing["candidate_ids"])},
    }

    try:
        with path.open("w", encoding="utf-8") as fh:
            json.dump(existing, fh, indent=2)
            fh.write("\n")
        os.chmod(path, 0o600)
        # Read-back verification: confirm the file on disk parses and matches.
        with path.open("r", encoding="utf-8") as fh:
            reloaded = json.load(fh)
        persisted_ok = (reloaded.get("lane") == args.lane
                        and reloaded.get("hypothesis_ids") == existing["hypothesis_ids"]
                        and reloaded.get("candidate_ids") == existing["candidate_ids"])
    except OSError as exc:
        payload["persisted"] = False
        payload["error"] = f"write_failed: {exc}"
        print(json.dumps(payload))
        return 3

    payload["persisted"] = persisted_ok
    payload["persisted_path"] = str(path)
    payload["file_mode"] = oct(path.stat().st_mode & 0o777)
    # P1.b: confirmation object {path, sha256, mode} so callers can prove the
    # write without trusting stdout alone.
    import hashlib
    with path.open("rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    payload["confirmation"] = {"path": str(path), "sha256": digest,
                               "mode": payload["file_mode"]}
    if not persisted_ok:
        payload["error"] = "readback_mismatch"

    print(json.dumps(payload))
    return 0 if persisted_ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
