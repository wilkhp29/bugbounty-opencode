#!/usr/bin/env python3
"""Dany request logger — validated per-dispatch request counter.

Records every dispatch at call time: UTC timestamp, method, route WITHOUT
query/IDs, status, and kind (deliberate/automatic). Deliberate and automatic
requests are kept in separate columns so browser-automatic traffic is never
mixed with intentional probes.

Usage (library):
    from request_logger import RequestLogger
    log = RequestLogger("/abs/STATE/request_log.csv")
    log.record("GET", "/api/products", 200, kind="deliberate", note="baseline")
    log.save()          # atomic flush after every small batch

Usage (CLI synthetic validation):
    python3 request_logger.py --validate /path/to/new.csv

CSV columns: timestamp_utc,method,route,status,kind,note
"""
import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ["timestamp_utc", "method", "route", "status", "kind", "note"]
VALID_KINDS = {"deliberate", "automatic"}


class RequestLogger:
    def __init__(self, csv_path: str):
        self.path = Path(csv_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.rows = []
        if self.path.exists():
            with self.path.open("r", newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames != COLUMNS:
                    raise ValueError(f"bad header: {reader.fieldnames}")
                self.rows = list(reader)
        else:
            with self.path.open("w", newline="", encoding="utf-8") as fh:
                csv.DictWriter(fh, fieldnames=COLUMNS).writeheader()

    def record(self, method: str, route: str, status, kind: str = "deliberate", note: str = "") -> dict:
        if kind not in VALID_KINDS:
            raise ValueError(f"kind must be one of {sorted(VALID_KINDS)}")
        row = {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "method": method.upper(),
            "route": route,  # caller must pass route WITHOUT query/IDs
            "status": str(status),
            "kind": kind,
            "note": note,
        }
        self.rows.append(row)
        return row

    def save(self) -> int:
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(self.rows)
        os.replace(tmp, self.path)
        os.chmod(self.path, 0o600)
        return len(self.rows)

    def totals(self) -> dict:
        out = {"total": len(self.rows), "deliberate": 0, "automatic": 0,
               "by_method": {}, "by_route": {}}
        for r in self.rows:
            out[r["kind"]] = out.get(r["kind"], 0) + 1
            out["by_method"][r["method"]] = out["by_method"].get(r["method"], 0) + 1
            out["by_route"][r["route"]] = out["by_route"].get(r["route"], 0) + 1
        return out


def validate(csv_path: str) -> dict:
    """Synthetic validation: write 4 known rows, read back, verify structure."""
    p = Path(csv_path)
    if p.exists():
        return {"status": "invalid", "reason": "csv already exists", "path": str(p)}
    log = RequestLogger(csv_path)
    log.record("GET", "/synthetic/a", 200, "deliberate", "synthetic")
    log.record("POST", "/synthetic/b", 201, "deliberate", "synthetic")
    log.record("GET", "/synthetic/c", 200, "automatic", "synthetic")
    log.record("PUT", "/synthetic/d", 200, "automatic", "synthetic")
    n = log.save()
    with p.open("r", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    checks = {
        "count_4_rows": n == 4 and len(rows) == 4,
        "methods": [r["method"] for r in rows] == ["GET", "POST", "GET", "PUT"],
        "kinds_separated": [r["kind"] for r in rows] == ["deliberate", "deliberate", "automatic", "automatic"],
        "route_no_query_or_ids": all("?" not in r["route"] and "/" in r["route"] for r in rows),
        "utc_timestamps": all("T" in r["timestamp_utc"] and r["timestamp_utc"].endswith("Z") for r in rows),
        "mode_0600": (p.stat().st_mode & 0o777) == 0o600,
        "reload_totals": RequestLogger(csv_path).totals()["total"] == 4,
    }
    ok = all(checks.values())
    return {"status": "ok" if ok else "mismatch", "rows_written": n, "rows_read": len(rows),
            "path": str(p), "mode": oct(p.stat().st_mode & 0o777), "checks": checks}


def main() -> int:
    ap = argparse.ArgumentParser(description="Dany request logger / validator")
    ap.add_argument("--validate", metavar="CSV_PATH",
                    help="run synthetic validation against a new CSV path (does not touch the target)")
    args = ap.parse_args()
    if args.validate:
        report = validate(args.validate)
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "ok" else 1
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
