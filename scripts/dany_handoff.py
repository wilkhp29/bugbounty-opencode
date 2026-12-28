#!/usr/bin/env python3
"""Validate and print a bounded phase handoff; never print evidence contents."""
import argparse
import json
import re
from pathlib import Path

PHASES = {"recon", "map", "hypotheses", "proof-review", "report"}
STATUSES = {"complete", "partial", "blocked"}
NEXT = PHASES | {"validation", "done", ""}


def read_handoff(campaign: Path, phase: str, batch: str = "") -> dict:
    root = campaign.resolve(strict=True)
    state = root / "STATE"
    if not state.is_dir() or state.is_symlink() or not (state / "SCOPE.md").is_file():
        raise ValueError("campaign state or scope missing")
    if batch and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", batch):
        raise ValueError("invalid batch")
    handoff = state / "handoffs" / f"{phase}{('-' + batch) if batch else ''}.json"
    if handoff.is_symlink() or handoff.stat().st_size > 8192:
        raise ValueError("invalid handoff file")
    data = json.loads(handoff.read_text())
    if not isinstance(data, dict) or set(data) != {"phase", "status", "artifacts", "counts", "blocker", "next"}:
        raise ValueError("invalid handoff fields")
    if data["phase"] != phase or data["status"] not in STATUSES:
        raise ValueError("invalid phase or status")
    if not isinstance(data["artifacts"], list) or len(data["artifacts"]) > 8:
        raise ValueError("invalid artifacts")
    for artifact in data["artifacts"]:
        if not isinstance(artifact, str) or not artifact.startswith("STATE/") or len(artifact) > 240:
            raise ValueError("invalid artifact path")
        path = root / artifact
        if not path.resolve(strict=True).is_relative_to(state) or not path.is_file():
            raise ValueError("artifact outside state or missing")
    counts = data["counts"]
    if not isinstance(counts, dict) or len(counts) > 8 or any(
        not isinstance(k, str) or len(k) > 32 or type(v) is not int or v < 0
        for k, v in counts.items()
    ):
        raise ValueError("invalid counts")
    for field in ("blocker", "next"):
        if not isinstance(data[field], str) or len(data[field]) > 160:
            raise ValueError(f"invalid {field}")
    if data["next"] not in NEXT or (data["blocker"] and not re.fullmatch(r"[a-z0-9_:-]{1,80}", data["blocker"])):
        raise ValueError("invalid next or blocker code")
    if data["status"] == "blocked" and not data["blocker"]:
        raise ValueError("blocked phase needs a reason")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("campaign", type=Path)
    parser.add_argument("phase", choices=sorted(PHASES))
    parser.add_argument("--batch", default="")
    args = parser.parse_args()
    try:
        data = read_handoff(args.campaign, args.phase, args.batch)
        result = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        if len(result) > 1200:
            raise ValueError("handoff exceeds main-context budget")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "invalid", "reason": str(exc)}))
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
