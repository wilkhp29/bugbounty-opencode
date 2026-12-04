#!/usr/bin/env python3
"""Atomically reserve lane-scoped hypothesis/candidate IDs for one run.

Requires BB_STATE_DIR to point to the current run's STATE directory. Gaps are
intentional: a reserved ID is never reused, even if no record is ultimately
written for it.
"""
import argparse
import fcntl
import json
import os
import re
import tempfile


LANES = ("AUTH", "BL", "EXP")


def highest_id(path, prefix, lane):
    highest = 0
    if not os.path.isfile(path):
        return highest
    pattern = re.compile(rf"^{prefix}-{lane}-(\d+)$")
    with open(path, encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{number}: invalid JSONL: {exc}")
            match = pattern.match(str(row.get("id", "")))
            if match:
                highest = max(highest, int(match.group(1)))
    return highest


def atomic_json(path, value):
    directory = os.path.dirname(path)
    fd, temp_path = tempfile.mkstemp(prefix=".id-reservations-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lane", required=True, choices=LANES)
    parser.add_argument("--hypotheses", type=int, default=1)
    parser.add_argument("--candidates", type=int, default=1)
    args = parser.parse_args()
    if args.hypotheses < 0 or args.candidates < 0 or not (args.hypotheses or args.candidates):
        parser.error("counts must be non-negative and at least one count must be positive")

    state_dir = os.environ.get("BB_STATE_DIR")
    if not state_dir:
        parser.error("BB_STATE_DIR must point at this run's STATE directory")
    state_dir = os.path.realpath(state_dir)
    locks_dir = os.path.join(state_dir, ".locks")
    os.makedirs(locks_dir, exist_ok=True)
    reservations_path = os.path.join(locks_dir, "id_reservations.json")
    lock_path = os.path.join(locks_dir, "id_reservations.lock")

    with open(lock_path, "a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            if os.path.exists(reservations_path):
                with open(reservations_path, encoding="utf-8") as stream:
                    reservations = json.load(stream)
            else:
                reservations = {}

            result = {"lane": args.lane, "hypotheses": [], "candidates": []}
            for kind, ledger, prefix, count in (
                ("hypotheses", "hypotheses.jsonl", "HYPO", args.hypotheses),
                ("candidates", "candidates.jsonl", "CAND", args.candidates),
            ):
                key = f"{prefix}-{args.lane}"
                last = max(
                    int(reservations.get(key, 0)),
                    highest_id(os.path.join(state_dir, ledger), prefix, args.lane),
                )
                allocated = [f"{key}-{n:02d}" for n in range(last + 1, last + count + 1)]
                result[kind] = allocated
                reservations[key] = last + count

            atomic_json(reservations_path, reservations)
            print(json.dumps(result, separators=(",", ":")))
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


if __name__ == "__main__":
    main()
