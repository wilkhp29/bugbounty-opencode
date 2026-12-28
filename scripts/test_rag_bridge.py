#!/usr/bin/env python3
"""Tests for bb_rag_bridge — >=8 unit tests + acceptance (insert->query)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_rag_bridge import RagBridge, sanitize


class TestSanitize(unittest.TestCase):
    def test_sanitize_strips_bearer(self):
        out = sanitize("header Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig")
        self.assertNotIn("eyJhbGci", out)
        self.assertIn("[REDACTED:", out)

    def test_sanitize_strips_email(self):
        out = sanitize("user is alice@example.com and bob@test.org")
        self.assertNotIn("alice@example.com", out)
        self.assertNotIn("bob@test.org", out)

    def test_sanitize_strips_api_key(self):
        out = sanitize("api_key = sk-1234567890abcdef1234567890abcdef")
        self.assertNotIn("sk-1234567890", out)

    def test_sanitize_deterministic(self):
        a = sanitize("token: abc123 secret = xyz")
        b = sanitize("token: abc123 secret = xyz")
        self.assertEqual(a, b)

    def test_sanitize_type_error(self):
        with self.assertRaises(TypeError):
            sanitize(None)


class TestRagBridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bridge = RagBridge(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _entry(self, pid="p1", **over):
        base = {
            "id": pid, "surface": "api", "category": "access-control",
            "technique": "idor-bola", "maturity": "heuristic",
            "summary": "Object-level authorization missing on item endpoint",
        }
        base.update(over)
        return base

    def test_insert_requires_fields(self):
        with self.assertRaises(ValueError):
            self.bridge.insert({"id": "x"})

    def test_insert_and_query_roundtrip(self):
        self.bridge.insert(self._entry())
        results = self.bridge.query("object level authorization missing")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "p1")
        self.assertEqual(results[0]["category"], "access-control")

    def test_insert_sanitizes_summary(self):
        self.bridge.insert(self._entry("p2",
            summary="User admin@corp.com has token: abcsecret123"))
        results = self.bridge.query("test")
        self.assertNotIn("admin@corp.com", results[0]["summary"])

    def test_query_filters_by_category(self):
        self.bridge.insert(self._entry("p1", category="access-control"))
        self.bridge.insert(self._entry("p2", category="injection"))
        results = self.bridge.query("x", filters={"category": "injection"})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "p2")

    def test_query_filters_by_domain(self):
        self.bridge.insert(self._entry("p1", domain="ecommerce"))
        self.bridge.insert(self._entry("p2", domain="fintech"))
        results = self.bridge.query("x", filters={"domain": "fintech"})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "p2")

    def test_update_score_positive(self):
        self.bridge.insert(self._entry())
        out = self.bridge.update_score("p1", 1.0)
        self.assertEqual(out["score"], 2.0)
        self.assertTrue(out["persisted"])

    def test_update_score_negative_retroactive(self):
        self.bridge.insert(self._entry())
        self.bridge.update_score("p1", -0.5)
        results = self.bridge.query("x")
        self.assertLess(results[0]["score"], 1.0)

    def test_update_score_unknown_pattern(self):
        with self.assertRaises(KeyError):
            self.bridge.update_score("nope", 1.0)

    def test_mark_review_accepted(self):
        self.bridge.insert(self._entry())
        out = self.bridge.mark_review("p1", "accepted")
        self.assertEqual(out["human_review"], "accepted")
        self.assertEqual(out["score"], 2.0)

    def test_mark_review_rejected_decrements(self):
        self.bridge.insert(self._entry())
        out = self.bridge.mark_review("p1", "rejected")
        self.assertEqual(out["score"], 0.0)
        results = self.bridge.query("x")
        self.assertEqual(results[0]["result"], "rejected")

    def test_mark_review_invalid_decision(self):
        self.bridge.insert(self._entry())
        with self.assertRaises(ValueError):
            self.bridge.mark_review("p1", "maybe")

    def test_persistence_across_instances(self):
        self.bridge.insert(self._entry("p9"))
        bridge2 = RagBridge(self.tmp.name)
        results = bridge2.query("x")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "p9")

    def test_scores_file_mode_0600(self):
        import os
        self.bridge.insert(self._entry())
        mode = os.stat(self.bridge.scores_path).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_corpus_jsonl_append(self):
        self.bridge.insert(self._entry("p1"))
        self.bridge.insert(self._entry("p2"))
        lines = self.bridge.corpus_path.read_text().strip().split("\n")
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["id"], "p1")


class TestAcceptance(unittest.TestCase):
    """Acceptance: synthetic insert -> query recovers it (no network)."""

    def test_acceptance_insert_then_query_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = RagBridge(tmp)
            bridge.insert({
                "id": "accept-1", "surface": "web", "category": "input-validation",
                "technique": "stored-xss-in-comment", "maturity": "heuristic",
                "summary": "Comment field rendered without encoding allows script injection",
                "domain": "ecommerce",
            })
            results = bridge.query("stored xss in product comment",
                                   filters={"domain": "ecommerce"}, top_k=3)
            self.assertGreaterEqual(len(results), 1)
            self.assertEqual(results[0]["id"], "accept-1")
            # Sanitization applied: no secrets in stored summary.
            self.assertNotIn("Bearer", results[0]["summary"])


if __name__ == "__main__":
    unittest.main()
