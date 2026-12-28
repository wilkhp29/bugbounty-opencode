#!/usr/bin/env python3
"""test_run12_evidence.py — Run 12: >=10 tests for runtime evidence coupling.

These tests deliberately try post-hoc reconstruction, tampering, missing
controls and credential leaks.  Confirmation is only allowed with a record
persisted by the probe's EvidenceRecorder and unchanged at verification time.
"""
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_evidence import (EvidenceRecorder, evidence_dir_for, load_evidence,
                         persist_evidence, reclassify_without_evidence,
                         sanitize_record, validate_evidence_record,
                         verify_result_evidence)


def base_record(classe="bola", **extra):
    rec = {
        "probe_id": "run12-bola-abc123",
        "timestamp": "2026-12-28T14:00:00Z",
        "classe": classe,
        "surface": "/api/BasketItems/25",
        "actor_alias": "A",
        "request_sanitized": {
            "method": "GET", "path": "/api/BasketItems/25",
            "body_shape": {}, "headers_relevant": {"Accept": "application/json"},
        },
        "response_evidence": {"status": 200},
        "control": {
            "request_sanitized": {
                "method": "GET", "path": "/api/BasketItems/25",
                "body_shape": {}, "headers_relevant": {}},
            "response_evidence": {"status": 401},
            "diff_explicito": "A=200 anon=401",
        },
        "identity_proof": {
            "endpoint": "/rest/user/whoami",
            "response_sanitized": {"user": {"id": 33}},
            "campo_que_prova_identidade": "UserId=34 owner=B != attacker=A(33)",
            "verified": True,
        },
        "impacto": "A reads B-owned basket item",
        "reproducao": "A GET /api/BasketItems/25 -> 200 BasketId=10 owner B",
        "verdict": "confirmed",
    }
    if classe == "bola":
        rec["attacker_id"] = 33
        rec["owner_id"] = 34
        rec["owner_marker"] = '"BasketId": 10'
        rec["response_evidence"] = {
            "status": 200,
            "paired_responses": {
                "a_on_b": {"status": 200, "body_excerpt":
                           '{"id":25,"BasketId":10,"ProductId":1}'},
                "b_on_b": {"status": 200, "body_excerpt":
                           '{"id":25,"BasketId":10,"ProductId":1}'},
                "a_on_a": {"status": 200, "body_excerpt":
                           '{"id":24,"BasketId":9,"ProductId":1}'},
                "anon_on_b": {"status": 401, "body_excerpt":
                              '{"error":"No Authorization header"}'},
            },
        }
    rec.update(extra)
    return rec


def persist_and_metadata(rec, tmp, requested="confirmed"):
    recorder = EvidenceRecorder(tmp, rec["probe_id"])
    final = recorder.persist(rec, requested)
    result = {"verdict": requested, "endpoint": rec["surface"]}
    meta = recorder.metadata(result)
    return recorder, final, meta


class EvidenceContractTests(unittest.TestCase):
    def test_01_valid_bola_confirms_and_metadata_verifies(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, final, meta = persist_and_metadata(base_record(), td)
            self.assertEqual(final, "confirmed")
            self.assertTrue(meta["evidence_recorded_at_runtime"])
            check = verify_result_evidence(meta)
            self.assertTrue(check["valid"], check)

    def test_02_file_permissions_are_0600_and_dir_0700(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, _, _ = persist_and_metadata(base_record(), td)
            path = Path(recorder.path)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(evidence_dir_for(td).stat().st_mode),
                             0o700)

    def test_03_post_hoc_reconstruction_without_runtime_flag_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, _, meta = persist_and_metadata(base_record(), td)
            posthoc = dict(meta)
            posthoc["evidence_recorded_at_runtime"] = False
            check = verify_result_evidence(posthoc)
            self.assertFalse(check["valid"])
            self.assertIn("not_recorded_at_runtime", check["errors"])

    def test_04_post_hoc_evidence_file_not_linked_to_runtime_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record()
            persisted = persist_evidence(td, rec)
            fake_result = {
                "verdict": "confirmed",
                "evidence_recorded_at_runtime": True,
                "evidence_verdict_final": "confirmed",
                "evidence_path": persisted["path"],
                "evidence_sha256": persisted["sha256"],
                "evidence_probe_id": rec["probe_id"],
                "evidence_runtime_nonce": "fabricated-nonce",
                "evidence_persisted_ns": 123,
            }
            check = verify_result_evidence(fake_result)
            self.assertFalse(check["valid"])
            self.assertIn("nonce_mismatch", check["errors"])
            self.assertIn("persist_timestamp_mismatch", check["errors"])

    def test_05_tampering_after_persist_detected_by_hash(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, _, meta = persist_and_metadata(base_record(), td)
            p = Path(recorder.path)
            data = json.loads(p.read_text())
            data["impacto"] = "tampered impact"
            p.write_text(json.dumps(data))
            check = verify_result_evidence(meta)
            self.assertFalse(check["valid"])
            self.assertIn("evidence_hash_mismatch", check["errors"])

    def test_06_missing_evidence_file_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, _, meta = persist_and_metadata(base_record(), td)
            Path(recorder.path).unlink()
            check = verify_result_evidence(meta)
            self.assertFalse(check["valid"])
            self.assertIn("evidence_file_missing", check["errors"])

    def test_07_bola_missing_paired_response_downgrades_confirmed(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record()
            rec["response_evidence"] = {"status": 200}
            recorder, final, meta = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertTrue(meta["evidence_downgraded"])
            self.assertFalse(recorder.validation["confirmed_ok"])
            self.assertIn("bola:missing_paired_responses",
                          recorder.validation["confirmed_errors"])

    def test_08_bola_attacker_equals_owner_downgrades(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record(owner_id=33)
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("bola:attacker_is_owner",
                          recorder.validation["confirmed_errors"])

    def test_09_bola_owner_marker_absent_from_positive_response(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record(owner_marker='"BasketId": 99')
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("bola:owner_marker_absent_in_a_on_b",
                          recorder.validation["confirmed_errors"])

    def test_10_bola_anon_control_not_denied_downgrades(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record()
            rec["response_evidence"]["paired_responses"]["anon_on_b"] = {
                "status": 200, "body_excerpt": "leaked"}
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("bola:anon_on_b_not_denied",
                          recorder.validation["confirmed_errors"])

    def test_11_confirmed_without_recorder_persist_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            recorder = EvidenceRecorder(td, "run12-bola-neverpersisted")
            meta = recorder.metadata({"verdict": "confirmed",
                                      "endpoint": "/api/X"})
            self.assertEqual(meta["verdict"], "candidate")
            self.assertFalse(meta["evidence_recorded_at_runtime"])
            check = verify_result_evidence(meta)
            self.assertFalse(check["valid"])
            self.assertIn("not_recorded_at_runtime", check["errors"])

    def test_12_sanitization_removes_secrets_tokens_and_emails(self):
        rec = base_record(
            response_evidence={
                "status": 200,
                "token": "eyJhbGciOiJIUzI1NiJ9.eyJpZCI6MzN9.signaturevalue",
                "cookie": "token=supersecretcookievalue",
                "authorization": "Bearer supersecretbearer",
                "note": "contact run8a@test.local password=Plaintext123!",
                "password": "$2b$10$abcdefghijklmnopqrstuvABCDEFGHIJKLMNOPQRSTUVWXYZ0123",
            })
        clean = sanitize_record(rec)
        blob = json.dumps(clean)
        self.assertNotIn("eyJhbGci", blob)
        self.assertNotIn("supersecretcookievalue", blob)
        self.assertNotIn("supersecretbearer", blob)
        self.assertNotIn("run8a@test.local", blob)
        self.assertNotIn("Plaintext123!", blob)
        self.assertNotIn("$2b$10$", blob)
        self.assertEqual(clean["response_evidence"]["token"], "[REDACTED]")
        self.assertEqual(clean["response_evidence"]["password"], "[REDACTED]")

    def test_13_reclassify_confirmed_without_evidence_demoted(self):
        findings = [
            {"id": "f1", "verdict": "confirmed", "route": "/api/X"},
            {"id": "f2", "verdict": "candidate", "route": "/api/Y"},
        ]
        out = reclassify_without_evidence(findings, state_dir="/tmp")
        self.assertEqual(out[0]["verdict"], "candidate")
        self.assertEqual(out[0]["evidence_reclassification"]["reason"],
                         "confirmed_without_runtime_evidence")
        self.assertEqual(out[1]["verdict"], "candidate")
        self.assertNotIn("evidence_reclassification", out[1])

    def test_14_unsafe_probe_id_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record(probe_id="../../escape")
            with self.assertRaises(ValueError):
                persist_evidence(td, rec)

    def test_15_xss_confirmation_requires_observed_execution_and_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record("xss")
            rec["probe_id"] = "run12-xss-nodialog"
            rec["surface"] = "/#/search"
            rec["response_evidence"] = {
                "status": 200,
                "execution": {"dialog": [], "callback": [], "dom_marker": False},
                "screenshot_path": "",
                "dom_path": "",
            }
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("xss:no_observed_execution",
                          recorder.validation["confirmed_errors"])

    def test_16_csrf_confirmation_requires_before_after_state_diff(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record("csrf")
            rec["probe_id"] = "run12-csrf-same-state"
            rec["surface"] = "/profile"
            rec["response_evidence"] = {
                "status": 200, "cross_origin": True, "effect_observed": True,
                "before_state": {"username": "same"},
                "after_state": {"username": "same"},
                "token_validated": False, "origin_validated": False,
            }
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("csrf:state_unchanged",
                          recorder.validation["confirmed_errors"])

    def test_17_clickjacking_confirmation_requires_interaction_and_control(self):
        with tempfile.TemporaryDirectory() as td:
            rec = base_record("clickjacking")
            rec["probe_id"] = "run12-click-header-only"
            rec["surface"] = "/#/login"
            rec["response_evidence"] = {
                "status": 200, "framed": True,
                "interactive_sensitive_action": False,
                "headers_missing": True,
            }
            rec["control"]["response_evidence"] = {"status": 200,
                                                   "blocked": False}
            recorder, final, _ = persist_and_metadata(rec, td)
            self.assertEqual(final, "candidate")
            self.assertIn("clickjacking:no_sensitive_action",
                          recorder.validation["confirmed_errors"])
            self.assertIn("clickjacking:negative_control_not_blocked",
                          recorder.validation["confirmed_errors"])

    def test_18_load_evidence_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            recorder, _, _ = persist_and_metadata(base_record(), td)
            loaded = load_evidence(td, "run12-bola-abc123")
            self.assertEqual(loaded["probe_id"], "run12-bola-abc123")
            self.assertEqual(loaded["verdict"], "confirmed")


if __name__ == "__main__":
    unittest.main()
