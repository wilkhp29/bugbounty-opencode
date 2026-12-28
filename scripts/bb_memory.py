#!/usr/bin/env python3
"""bb_memory — STATE/memory/{patterns.json, skips.json} cross-run memory
(Run 2, FASE 1i).

patterns.json: {pattern_id: {hits, misses, last_used, domain}}
skips.json:    {skip_key: {reason, ts}} — hypotheses/actions already tried
               and rejected, so a 2nd run does not repeat them.

Skip key = sha256(route + method + classe + limite) truncated to 16 hex,
matching bb_matrix_generate dedup keys.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def skip_key(route: str, method: str, classe: str, limite: str,
             fonte: str = "") -> str:
    raw = f"{route}|{method}|{classe}|{limite}|{fonte}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class Memory:
    def __init__(self, state_dir: str | Path):
        self.dir = Path(state_dir) / "memory"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.patterns_path = self.dir / "patterns.json"
        self.skips_path = self.dir / "skips.json"
        self.patterns = self._load(self.patterns_path)
        self.skips = self._load(self.skips_path)

    @staticmethod
    def _load(path: Path) -> dict:
        if path.exists():
            try:
                return json.loads(path.read_text())
            except json.JSONDecodeError:
                return {}
        return {}

    def _persist(self, path: Path, data: dict) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(path)

    # ---- patterns ----
    def record_pattern(self, pattern_id: str, hit: bool,
                       domain: str = "generic") -> dict:
        entry = self.patterns.setdefault(pattern_id, {
            "hits": 0, "misses": 0, "last_used": _now(), "domain": domain})
        if hit:
            entry["hits"] += 1
        else:
            entry["misses"] += 1
        entry["last_used"] = _now()
        self._persist(self.patterns_path, self.patterns)
        return entry

    def pattern_success_rate(self, pattern_id: str) -> float:
        e = self.patterns.get(pattern_id)
        if not e:
            return 0.0
        total = e["hits"] + e["misses"]
        return e["hits"] / total if total else 0.0

    # ---- skips ----
    def is_skipped(self, route: str, method: str, classe: str,
                   limite: str, fonte: str = "") -> bool:
        return skip_key(route, method, classe, limite, fonte) in self.skips

    def record_skip(self, route: str, method: str, classe: str,
                    limite: str, reason: str = "", fonte: str = "") -> dict:
        key = skip_key(route, method, classe, limite, fonte)
        self.skips[key] = {"route": route, "method": method,
                           "classe": classe, "limite": limite,
                           "fonte": fonte,
                           "reason": reason, "ts": _now()}
        self._persist(self.skips_path, self.skips)
        return self.skips[key]

    def skipped_count(self) -> int:
        return len(self.skips)

    def stats(self) -> dict:
        return {
            "patterns": len(self.patterns),
            "skips": self.skipped_count(),
            "patterns_path": str(self.patterns_path),
            "skips_path": str(self.skips_path),
        }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="cross-run memory")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()
    mem = Memory(args.state_dir)
    print(json.dumps(mem.stats(), indent=2))
