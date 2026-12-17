import hashlib
import tempfile
import sqlite3
import json
import unittest
from pathlib import Path
if __package__:
    from .audit_report import diagnostic, compact
else:
    from audit_report import diagnostic, compact


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / "STATE"
        self.state.mkdir(mode=0o700)
        (self.state / "tmp").mkdir(mode=0o700)
        data = {
            "api_inventory.jsonl": '{"id":"a","route":"/demo","methods":"GET"}',
            "api_priorities.md": "| GET /demo | P1 |",
            "hypotheses.jsonl": '{"id":"h","status":"pending"}',
            "hypothesis_queue.jsonl": '{"id":"h","status":"pending"}',
            "candidates.jsonl": '{"id":"c","status":"pending","hypothesis_id":"h"}',
            "recon_score.json": '{"score":75}',
            "tmp/root.html": "<html></html>",
        }
        for name, value in data.items():
            (self.state / name).write_text(value)
        for prefix in ("REPORT", "METRICS", "EGM_REVIEW"):
            for folder in (self.root, self.state):
                (folder / (prefix + "1.md")).write_text("demo")
        for path in self.root.rglob("*"):
            if path.is_file():
                path.chmod(0o600)

    def test_baseline(self):
        code, result = diagnostic(self.root)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(result["audit_ms"], 0)

    def test_malformed(self):
        (self.state / "candidates.jsonl").write_text("private_marker")
        code, result = diagnostic(self.root)
        self.assertEqual(code, 2)
        self.assertNotIn("private_marker", str(result))

    def test_link(self):
        (self.root / "link").symlink_to(self.state)
        self.assertEqual(diagnostic(self.root)[0], 2)

    def test_drift(self):
        (self.state / "REPORT1.md").write_text("changed")
        (self.state / "hypothesis_queue.jsonl").write_text("")
        (self.state / "hypotheses.jsonl").write_text('{"id":"other","status":"pending"}')
        self.assertEqual(set(diagnostic(self.root)[1]["issues"]),
                         {"missing_or_divergent_REPORT", "queue_mismatch", "orphan_candidate"})

    def test_corrupt_db(self):
        (self.root / "campaign.sqlite3").write_text("broken")
        self.assertEqual(diagnostic(self.root)[0], 2)

    def test_duplicate_id(self):
        inventory = self.state / "api_inventory.jsonl"
        inventory.write_text(inventory.read_text() + "\n" + inventory.read_text())
        self.assertIn("duplicate_inventory_ids", diagnostic(self.root)[1]["issues"])


    def test_resume_after_rollback_and_same_count_drift(self):
        db = self.root / "campaign.sqlite3"
        conn = sqlite3.connect(db)
        db.chmod(0o600)
        for table in ("events", "actions", "findings", "hypotheses"):
            conn.execute(f"CREATE TABLE {table}(id TEXT)")
        conn.execute("CREATE TABLE state(key TEXT, value TEXT)")
        conn.execute("INSERT INTO state VALUES (?,?)", ("stage", json.dumps("complete")))
        conn.execute("INSERT INTO hypotheses VALUES ('other')")
        conn.commit()
        conn.execute("UPDATE hypotheses SET id='h'")
        conn.close()
        code, report = diagnostic(self.root)
        self.assertEqual(code, 1)
        self.assertIn("sqlite_jsonl_id_mismatch", report["issues"])
        self.assertFalse(report["coverage_verified"])
        self.assertEqual(report["sqlite"]["stage"], "complete")
        self.assertEqual(diagnostic(self.root)[1]["sqlite"], report["sqlite"])

    def test_untrusted_status(self):
        (self.state / "candidates.jsonl").write_text(json.dumps(
            dict(id="c", status="private_marker", hypothesis_id="h")))
        result = diagnostic(self.root)[1]
        self.assertNotIn("private_marker", str(result))
        self.assertEqual(result["candidates"]["unknown"], 1)


    def test_external_proof_and_missing_evidence(self):
        (self.state / "findings.jsonl").write_text(json.dumps(dict(
            id="f", status="confirmed", candidate_id="c", poc_path="../external")))
        issues = diagnostic(self.root)[1]["issues"]
        self.assertIn("confirmation_link_mismatch", issues)
        self.assertIn("missing_documentation", issues)
        self.assertIn("missing_or_external_proof", issues)

    def test_duplicate_priorities(self):
        p = self.state / "api_priorities.md"
        p.write_text((p.read_text() + "\n") * 2)
        self.assertIn("duplicate_priorities", diagnostic(self.root)[1]["issues"])

    def test_invalid_score(self):
        for value in [101, -1, True, "99"]:
            (self.state / "recon_score.json").write_text(json.dumps({"score": value}))
            self.assertIn("score_unverified", diagnostic(self.root)[1]["issues"])

    def test_complete_documentation_is_not_proof_of_coverage(self):
        (self.state / "candidates.jsonl").write_text(json.dumps(dict(
            id="c", status="confirmed", hypothesis_id="h", verification_session_id="review-1")))
        (self.state / "proof.md").write_text("synthetic")
        (self.state / "proof.md").chmod(0o600)
        p = self.state / "findings.jsonl"
        p.write_text(json.dumps(dict(id="f", status="confirmed", candidate_id="c",
            impact="demo", evidence="demo", repro_steps=["demo"], poc_path="STATE/proof.md",
            severity="low", remediation="demo", benign_explanations_ruled_out=["demo"], reproduction_reference="synthetic review 1",
            poc_sha256=hashlib.sha256(b"synthetic").hexdigest())))
        p.chmod(0o600)
        result = diagnostic(self.root)[1]
        self.assertIn("conflicting_confirmation_status", result["issues"])
        for filename in ("hypotheses.jsonl", "hypothesis_queue.jsonl"):
            (self.state / filename).write_text(json.dumps(dict(id="h", status="confirmed")))
        code, result = diagnostic(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(result["reported_confirmations"], 1)
        self.assertFalse(result["coverage_verified"])
        self.assertNotIn("missing_or_external_proof", result["issues"])
        (self.state / "proof.md").write_text("")
        problems = diagnostic(self.root)[1]["issues"]
        self.assertIn("empty_proof", problems)
        self.assertIn("proof_digest_mismatch", problems)
        record = json.loads(p.read_text())
        record.update(impact="TODO", evidence={}, repro_steps=[], reproduction_reference="")
        p.write_text(json.dumps(record))
        problems = diagnostic(self.root)[1]["issues"]
        self.assertIn("missing_documentation", problems)
        self.assertIn("missing_reproduction_reference", problems)


    def test_telemetry_deduplication(self):
        path = self.state / "tool_events.jsonl"
        event = dict(event_id="private_marker", outcome="timeout", duration_ms=100, tokens=7)
        path.write_text("\n".join(map(json.dumps, [event, event, dict(event, event_id="b", outcome="success")])))
        result = diagnostic(self.root)[1]
        self.assertNotIn("private_marker", str(result))
        self.assertEqual(result["telemetry"]["tokens"], 14)
        self.assertEqual(result["telemetry"]["cumulative_tool_ms"], 200)
        self.assertEqual(result["telemetry"]["outcomes"], {"timeout":1,"success":1})

    def test_telemetry_conflict(self):
        path = self.state / "tool_events.jsonl"
        event = dict(event_id="a", outcome="error", duration_ms=10)
        path.write_text(json.dumps(event) + "\n" + json.dumps(dict(event, duration_ms=20)))
        report = diagnostic(self.root)[1]
        self.assertIn("conflicting_tool_event", report["issues"])
        self.assertIsNone(report["telemetry"]["tokens"])

    def test_invalid_telemetry(self):
        path = self.state / "tool_events.jsonl"
        path.write_text(json.dumps(dict(event_id="a", outcome="success", duration_ms=-1)))
        self.assertEqual(diagnostic(self.root)[0], 2)

    def test_absent_telemetry(self):
        self.assertFalse(diagnostic(self.root)[1]["telemetry"]["available"])


    def test_no_confirmation_is_not_a_perfect_score(self):
        doc = diagnostic(self.root)[1]["documentation"]
        self.assertEqual(doc["confirmation"]["total"], 0)
        self.assertEqual(doc["map"]["missing"]["source"], 1)
        self.assertEqual(doc["hypotheses"]["missing"]["expectation_source"], 1)
        self.assertEqual(doc["validation"]["missing"]["control_result"], 1)

    def test_last_record_only(self):
        path = self.state / "hypotheses.jsonl"
        with path.open("a") as f:
            f.write("\n" + json.dumps(dict(id="h", status="pending", evidence="demo",
                expected_behavior="demo", expectation_source="spec", falsifier="demo")))
        doc = diagnostic(self.root)[1]["documentation"]
        self.assertEqual(doc["hypotheses"], dict(total=1, complete=1, missing={}))


    def test_scope_conflict(self):
        p = self.state / "api_inventory.jsonl"
        row = json.loads(p.read_text())
        row.update(in_scope=False, status="tested")
        p.write_text(json.dumps(row))
        issues = diagnostic(self.root)[1]["issues"]
        self.assertIn("excluded_operation_marked_tested", issues)
        self.assertIn("missing_exclusion_reason", issues)

    def test_saved_asset_is_not_review(self):
        p = self.state / "recon_assets.jsonl"
        p.write_text(json.dumps(dict(id="a", status="saved", evidence="demo")))
        p.chmod(0o600)
        report = diagnostic(self.root)[1]
        brief = compact(report)
        self.assertEqual(brief["records"]["re_first"], dict(complete=0, total=1))
        self.assertEqual(brief["issues"], report["issues"])
        self.assertLess(len(json.dumps(brief)), len(json.dumps(report)))

    def test_latency_ignores_repeated_events(self):
        p = self.state / "tool_events.jsonl"
        events = [dict(event_id=str(i), duration_ms=i, outcome="success") for i in range(1,21)]
        p.write_text("\n".join(map(json.dumps, events + events[-1:])))
        metrics = diagnostic(self.root)[1]["telemetry"]
        self.assertEqual(metrics["p95_ms"], 19)
        self.assertEqual(metrics["missing_token_counts"], 20)


    def test_activity_reference(self):
        p = self.state / "hypotheses.jsonl"
        p.write_text(json.dumps(dict(id="h", status="pending", asset_id="ref")))
        self.assertIn("unknown_asset_reference", diagnostic(self.root)[1]["issues"])
        (self.state / "activity.log").write_text("event | ref | demo")
        self.assertNotIn("unknown_asset_reference", diagnostic(self.root)[1]["issues"])


if __name__ == "__main__":
    unittest.main()
