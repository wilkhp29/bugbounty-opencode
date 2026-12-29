"""Offline report integrity check. Never emit source records or secrets."""
import stat
import hashlib
import json
import sys
import time
import sqlite3
from contextlib import closing
from collections import Counter
from pathlib import Path


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def same_content(left, right):
    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            chunk = a.read(131072)
            if chunk != b.read(131072):
                return False
            if not chunk:
                return True


def latest(path, records=None):
    result = {}
    for row in rows(path):
        key = row["id"]
        if not key or not row["status"]:
            raise ValueError("missing identifier or status")
        result[key] = row["status"]
        if records is not None:
            records[key] = row
    return result


def status_counts(records):
    allowed = {"pending", "testing", "confirmed", "inconclusive", "rejected",
               "unresolved", "blocked", "ruled_out", "queued", "completed"}
    return Counter(value if value in allowed else "unknown" for value in records.values())


def telemetry(path):
    """Aggregate terminal tool events without exposing input or model output."""
    if not path.is_file():
        return {"available": False}, []
    seen = {}
    counts = Counter()
    issues = set()
    duplicates = 0
    for item in rows(path):
        key = item["event_id"]
        status = item["outcome"]
        elapsed = item["duration_ms"]
        tokens = item.get("tokens")
        if not isinstance(key, str) or not key.strip() or status not in {
            "success", "error", "timeout", "cancelled"
        } or type(elapsed) is not int or elapsed < 0 or (
            tokens is not None and (type(tokens) is not int or tokens < 0)
        ):
            raise ValueError("invalid event")
        metrics = (status, elapsed, tokens)
        if key in seen:
            duplicates += 1
            if seen[key] != metrics:
                issues.add("conflicting_tool_event")
            continue
        seen[key] = metrics
        counts[status] += 1
    if not seen:
        return {"available": False}, ["empty_telemetry"]
    durations = sorted(v[1] for v in seen.values())
    return dict(available=True, p95_ms=durations[(95 * len(durations) - 1) // 100],
                missing_token_counts=sum(v[2] is None for v in seen.values()),
                unique_events=len(seen), duplicates=duplicates,
                outcomes=dict(counts), cumulative_tool_ms=sum(v[1] for v in seen.values()),
                tokens=sum(v[2] for v in seen.values())
                if all(v[2] is not None for v in seen.values()) else None), sorted(issues)


def audit(root):
    if not root.is_dir():
        raise FileNotFoundError
    if root.is_symlink():
        raise ValueError("linked input")
    state = root / "STATE"
    issues = []
    browser_artifacts = list((state / "evidence").glob("browser-*.json")) if (state / "evidence").is_dir() else []
    browser_valid = 0
    for artifact in browser_artifacts:
        try:
            item = json.loads(artifact.read_text(encoding="utf-8"))
            if not isinstance(item.get("id"), str) or not isinstance(item.get("body_sha256"), str):
                issues.append("invalid_browser_artifact")
                continue
            if item.get("client_confirmed") and not (item.get("callback_hits", 0) or item.get("dialogs")):
                issues.append("browser_confirmation_without_execution_oracle")
                continue
            if type(item.get("blocked_requests", 0)) is not int:
                issues.append("invalid_browser_block_event")
                continue
            browser_valid += 1
        except (OSError, ValueError, TypeError):
            issues.append("invalid_browser_artifact")
    browser_summary = {"artifacts": len(browser_artifacts), "valid_artifacts": browser_valid,
                       "client_confirmed": sum(bool(json.loads(p.read_text(encoding="utf-8")).get("client_confirmed")) for p in browser_artifacts if p.is_file())}
    shared_dirs = bool(root.stat().st_mode & 0o077)
    shared_files = False
    for entry in root.rglob("*"):
        mode = entry.lstat().st_mode
        if stat.S_ISDIR(mode):
            shared_dirs |= bool(mode & 0o077)
        elif stat.S_ISREG(mode):
            shared_files |= bool(mode & 0o077)
        else:
            raise ValueError("linked or special input")
    if shared_dirs:
        issues.append("shared_directory_permissions")
    if shared_files:
        issues.append("shared_file_permissions")
    db = root / "campaign.sqlite3"
    snapshot = None
    if db.is_file():
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("BEGIN")
            if conn.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("invalid database")
            snapshot = {table: conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
                        for table in ("events", "actions", "hypotheses", "findings")}
            stage = conn.execute("SELECT value FROM state WHERE key='stage'").fetchone()
            valid = {"intake", "recon", "re_first", "map", "hypotheses", "validation",
                     "exploration", "poc", "report", "complete"}
            if not stage or json.loads(stage[0]) not in valid:
                raise ValueError("invalid stage")
            snapshot["stage"] = json.loads(stage[0])
            finding_ids = {row[0] for row in conn.execute("SELECT id FROM findings")}
            ids = {row[0] for row in conn.execute("SELECT id FROM hypotheses")}
    if not (state / "api_inventory.jsonl").is_file():
        if snapshot is not None and snapshot["findings"] and not (state / "findings.jsonl").is_file():
            issues.append("review_jsonl_missing")
        return dict(sqlite=snapshot, browser=browser_summary, issues=issues, coverage_verified=False,
                    status="incomplete", source="sqlite_only", inventory_rows=0, unique_routes=0,
                    priority_entries=0, hypotheses={}, candidates={}, reported_confirmations=0,
                    unresolved_hypotheses=0, documentation={})
    inventory = list(rows(state / "api_inventory.jsonl"))
    routes = {row["route"] for row in inventory}
    priority_rows = [line.split("|")[1].strip() for line in
                     (state / "api_priorities.md").read_text().splitlines()
                     if line.startswith("|") and " /" in line.split("|")[1]]
    priority = set(priority_rows)
    if len(priority_rows) != len(priority):
        issues.append("duplicate_priorities")
    expected = set()
    for item in inventory:
        methods = item["methods"]
        for method in ([methods] if isinstance(methods, str) else methods):
            operation = method.strip().upper() + " " + item["route"]
            if operation in expected and "duplicate_operations" not in issues:
                issues.append("duplicate_operations")
            expected.add(operation)
    if len(inventory) != len({item["id"] for item in inventory}):
        issues.append("duplicate_inventory_ids")
    if expected != priority:
        issues.append("inventory_priority_mismatch")
    if not inventory:
        issues.append("empty_inventory")
    if not priority:
        issues.append("missing_priorities")
    scores = json.loads((state / "recon_score.json").read_text())
    if type(scores.get("score")) not in (int, float) or not 0 <= scores["score"] <= 100 or scores.get("score_status", "").startswith("invalid"):
        issues.append("score_unverified")
    if priority and scores.get("components", {}).get("prioritized_handoff", {}).get("prioritized") == 0:
        issues.append("priority_count_conflict")
    if not any((state / "tmp" / name).is_file() for name in ("root.html", "index.html")):
        issues.append("original_html_unavailable")
    for pattern in ("REPORT*.md", "METRICS*.md", "EGM_REVIEW*.md"):
        names = {p.name for folder in (root, state) for p in folder.glob(pattern)}
        if not names or any(not (root / n).is_file() or not (state / n).is_file()
                            or not same_content(root / n, state / n) for n in names):
            issues.append("missing_or_divergent_" + pattern.split("*")[0])
    hypothesis_rows = {}
    hypotheses_path = state / "hypotheses.jsonl"
    queue_path = state / "hypothesis_queue.jsonl"
    hypotheses = latest(hypotheses_path, hypothesis_rows) if hypotheses_path.is_file() else {}
    queue_hypotheses = latest(queue_path) if queue_path.is_file() else {}
    if hypotheses != queue_hypotheses:
        issues.append("queue_mismatch")
    candidate_rows = {}
    candidate_path = state / "candidates.jsonl"
    candidates = latest(candidate_path, candidate_rows) if candidate_path.is_file() else {}
    links = {row["id"]: row.get("hypothesis_id") for row in candidate_rows.values()}
    if any(parent not in hypotheses for parent in links.values()):
        issues.append("orphan_candidate")
    if snapshot is not None and snapshot["hypotheses"] != len(hypotheses) and snapshot["hypotheses"] and (hypotheses_path.is_file() or queue_path.is_file()):
        issues.append("sqlite_jsonl_count_mismatch")
    elif snapshot is not None and ids != set(hypotheses) and hypotheses_path.is_file() and snapshot["hypotheses"] > 0:
        issues.append("sqlite_jsonl_id_mismatch")
    has_review_findings = (state / "findings.jsonl").is_file()
    if snapshot is not None and snapshot["findings"] > 0 and not has_review_findings:
        issues.append("review_jsonl_missing")
    if "unknown" in status_counts(hypotheses) or "unknown" in status_counts(candidates):
        issues.append("unknown_status")
    confirmed = {key for key, status in candidates.items() if status == "confirmed"}
    if any(hypotheses.get(links.get(key)) in {"pending", "testing", "queued", "rejected", "ruled_out", "inconclusive"}
           for key in confirmed):
        issues.append("conflicting_confirmation_status")
    findings = state / "findings.jsonl"
    records = {}
    if findings.is_file():
        for row in rows(findings):
            records[row["id"]] = row
    verified = [r for r in records.values() if r["status"] == "confirmed"]
    linked = {r.get("candidate_id") for r in verified}
    if confirmed != linked:
        issues.append("confirmation_link_mismatch")
    def meaningful(value):
        if isinstance(value, str):
            return value.strip().casefold() not in {"", "todo", "tbd", "n/a", "pending"}
        if isinstance(value, list):
            return bool(value) and all(meaningful(v) for v in value)
        if isinstance(value, dict):
            return any(meaningful(v) for v in value.values())
        return False

    def completeness(items, fields):
        missing = Counter()
        complete = 0
        for item in items:
            gaps = [key for key in fields if not meaningful(item.get(key))]
            missing.update(gaps)
            complete += int(not gaps)
        return dict(total=len(items), complete=complete, missing=dict(missing))

    asset_file = state / "recon_assets.jsonl"
    assets = {r["id"]: r for r in rows(asset_file)} if asset_file.exists() else {}
    excluded = {r["id"] for r in inventory if r.get("in_scope") is False
                or meaningful(r.get("excluded_reason"))}
    if any(r["id"] in excluded and r.get("status") in {"tested", "confirmed", "testing"}
           for r in inventory):
        issues.append("excluded_operation_marked_tested")
    if any(r.get("in_scope") is False and not meaningful(r.get("excluded_reason"))
           for r in inventory):
        issues.append("missing_exclusion_reason")
    activity = state / "activity.log"
    known_ids = set(assets) | {r["id"] for r in inventory}
    if activity.is_file():
        with activity.open(encoding="utf-8") as stream:
            for line in stream:
                columns = line.split("|", 2)
                if len(columns) == 3:
                    known_ids.add(columns[1].strip())
    if any(r.get("asset_id") and r["asset_id"] not in known_ids
                      for r in hypothesis_rows.values()):
        issues.append("unknown_asset_reference")
    for key in confirmed:
        record = candidate_rows[key]
        if record.get("verification_session_id") and record["verification_session_id"] == record.get("session_id"):
            issues.append("same_review_session")
            break
    documentation = {
        "scope": {"total":len(inventory), "excluded_or_deferred":len(excluded),
                  "unclassified":sum(type(r.get("in_scope")) is not bool for r in inventory)},
        "re_first": completeness(assets.values(), ("evidence", "status", "review_reference")),
        "map": completeness(inventory, ("source", "source_evidence", "auth_boundary", "status")),
        "hypotheses": completeness(hypothesis_rows.values(),
            ("expected_behavior", "expectation_source", "evidence", "falsifier")),
        "validation": completeness(candidate_rows.values(),
            ("evidence", "reason", "actual_behavior", "control_result")),
        "confirmation": completeness(verified, ("impact", "evidence", "reproduction_reference",
                                                "benign_explanations_ruled_out")),
    }
    if any(not meaningful(candidate_rows[key].get("verification_session_id"))
           for key in confirmed):
        issues.append("missing_review_reference")
    if documentation["confirmation"]["complete"] < len(verified):
        issues.append("incomplete_confirmation_record")
    defects = set()
    for row in verified:
        if not all(meaningful(row.get(k)) for k in ("impact", "evidence", "repro_steps")):
            defects.add("missing_documentation")
        if not all(meaningful(row.get(k)) for k in ("severity", "remediation")):
            defects.add("missing_triage_fields")
        path = Path(row.get("poc_path") or "")
        proof = root / path
        if path.is_absolute() or ".." in path.parts or not proof.is_file():
            defects.add("missing_or_external_proof")
            continue
        if proof.suffix.lower() not in {".md", ".py", ".sh"}:
            defects.add("unexpected_proof_format")
        if not proof.stat().st_size:
            defects.add("empty_proof")
        digest = row.get("poc_sha256")
        if not digest:
            defects.add("missing_proof_digest")
        else:
            with proof.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    defects.add("proof_digest_mismatch")
        if not meaningful(row.get("reproduction_reference")):
            defects.add("missing_reproduction_reference")
    issues.extend(sorted(defects))
    # SQLite is the runtime ledger; findings.jsonl is a human-review/export stage.
    # Its absence leaves reporting incomplete, while a present but divergent export is a real discrepancy.
    review_file_present = findings.is_file()
    if snapshot is not None and snapshot["findings"] != len(verified):
        if findings.is_file() and (snapshot["findings"] != len(records) or not verified and snapshot["findings"] > 0):
            issues.append("finding_count_mismatch")
    elif snapshot is not None and finding_ids != {r["id"] for r in verified} and snapshot["findings"] > 0 and findings.is_file():
        issues.append("finding_id_mismatch")
    if len(linked) != len(verified):
        issues.append("multiple_confirmations_per_candidate")
    open_states = {"pending", "queued", "testing", "blocked", "inconclusive", "unresolved"}
    unresolved = sum(status in open_states for status in hypotheses.values())
    if snapshot and snapshot["stage"] == "complete" and unresolved:
        issues.append("complete_with_open_items")
    return dict(sqlite=snapshot, browser=browser_summary, documentation=documentation, unresolved_hypotheses=unresolved, reported_confirmations=len(verified), inventory_rows=len(inventory), unique_routes=len(routes),
                priority_entries=len(priority), hypotheses=status_counts(hypotheses),
                candidates=status_counts(candidates), issues=issues)


def diagnostic(root):
    started = time.monotonic()
    try:
        report = audit(root)
        metrics, problems = telemetry(root / "STATE" / "tool_events.jsonl")
        report["telemetry"] = metrics
        report["issues"].extend(problems)
        blocking_issues = [issue for issue in report["issues"] if issue not in {"review_jsonl_missing", "finding_count_mismatch"} or (root / "STATE" / "findings.jsonl").is_file()]
        code = int(bool(blocking_issues))
    except (sqlite3.Error, OSError, ValueError, LookupError, TypeError, AttributeError) as exc:
        report = {"error": type(exc).__name__}
        code = 2
    report["schema_version"] = 1
    report["source"] = ("unavailable" if code == 2 else
                        report.get("source") if report.get("source") == "sqlite_only" else
                        "sqlite" if report.get("sqlite") is not None else
                        "jsonl" if "inventory_rows" in report else "missing")
    report["coverage_verified"] = False
    report["status"] = ("consistent", "discrepancies", "incomplete")[code]
    if "review_jsonl_missing" in report.get("issues", []):
        report["issues"].remove("review_jsonl_missing")
        if "finding_count_mismatch" in report.get("issues", []) and not (Path(root) / "STATE" / "findings.jsonl").is_file():
            report["issues"].remove("finding_count_mismatch")
        report["review_stage"] = "incomplete_review_jsonl_absent"
        report["status"] = "incomplete"
    if report.get("source") == "sqlite_only":
        report["status"] = "incomplete"
    report["audit_ms"] = round((time.monotonic() - started) * 1000, 3)
    return code, report


def compact(report):
    result = {key: value for key, value in report.items()
              if key not in {"documentation", "hypotheses", "candidates"}}
    result["records"] = {
        key: {"complete": item["complete"], "total": item["total"]} if "complete" in item else item
        for key, item in report.get("documentation", {}).items()
    }
    return result


if __name__ == "__main__":
    brief = len(sys.argv) == 3 and sys.argv[2] == "--compact"
    if len(sys.argv) != 2 and not brief:
        sys.exit(2)
    code, report = diagnostic(Path(sys.argv[1]))
    print(json.dumps(compact(report) if brief else report, separators=(",", ":")))
    sys.exit(code)
