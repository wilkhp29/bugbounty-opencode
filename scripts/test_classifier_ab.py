#!/usr/bin/env python3
"""Tests for bb_classifier_ab — >=8 tests + acceptance."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_classifier_ab import classify, classify_batch


class TestClassifierAB(unittest.TestCase):
    def test_class_a_when_both_true(self):
        h = {
            "oracle_pos": "200 with item.owner == requester",
            "oracle_neg": "403 when item.owner != requester",
            "probe_minimo": "GET /api/items/42 as user B",
            "route": "/api/items/{id}",
        }
        out = classify(h, {})
        self.assertEqual(out["classe"], "A")
        self.assertTrue(out["oracle_observavel"])
        self.assertTrue(out["superficie_triggerable"])
        self.assertTrue(out["budget_ok"])

    def test_class_b_missing_oracle(self):
        h = {"oracle_pos": "200 OK", "probe_minimo": "GET /x",
             "route": "/x"}
        out = classify(h, {})
        self.assertEqual(out["classe"], "B")
        self.assertFalse(out["oracle_observavel"])

    def test_class_b_missing_surface(self):
        h = {"oracle_pos": "200", "oracle_neg": "403"}
        out = classify(h, {})
        self.assertEqual(out["classe"], "B")
        self.assertFalse(out["superficie_triggerable"])

    def test_class_b_in_bb_zero_budget_rule(self):
        h = {"oracle_pos": "a", "oracle_neg": "b"}  # no surface -> B
        out = classify(h, {}, mode="BB")
        self.assertEqual(out["classe"], "B")
        self.assertFalse(out["budget_ok"])
        self.assertEqual(out["max_requests"], 0)
        self.assertEqual(out["blocked_reason"], "blocked-por-modo: class B in BB")

    def test_class_a_full_budget(self):
        h = {"oracle_pos": "a", "oracle_neg": "b",
             "probe_minimo": "GET /y", "route": "/y"}
        out = classify(h, {}, mode="BB")
        self.assertEqual(out["classe"], "A")
        self.assertIsNone(out["max_requests"])

    def test_wb_mode_allows_class_b(self):
        h = {"oracle_pos": "a", "oracle_neg": "b"}
        out = classify(h, {}, mode="WB")
        self.assertTrue(out["budget_ok"])

    def test_public_captcha_is_b_zero_budget(self):
        h = {
            "oracle_pos": "challenge answer returned",
            "oracle_neg": "no captcha response",
            "probe_minimo": "GET /rest/captcha",
            "route": "/rest/captcha",
            "public_by_design": True,
            "public_kind": "captcha",
        }
        out = classify(h, {}, mode="BB")
        self.assertEqual(out["classe"], "B")
        self.assertFalse(out["budget_ok"])
        self.assertEqual(out["max_requests"], 0)
        self.assertTrue(out["public_by_design"])

    def test_authenticated_idor_is_a_budget_allowed(self):
        h = {
            "oracle_pos": "owner A sees own basket item",
            "oracle_neg": "owner B is denied access to A item",
            "probe_minimo": "GET /api/BasketItems/owned-id as account B",
            "route": "/api/BasketItems/{id}",
            "public_by_design": False,
            "identity_validated": True,
        }
        out = classify(h, {}, mode="BB")
        self.assertEqual(out["classe"], "A")
        self.assertTrue(out["budget_ok"])
        self.assertIsNone(out["max_requests"])

    def test_invalid_mode_raises(self):
        with self.assertRaises(ValueError):
            classify({}, {}, mode="GRAY")

    def test_empty_hypothesis_is_class_b(self):
        out = classify({}, {})
        self.assertEqual(out["classe"], "B")

    def test_batch_classification(self):
        batch = [
            {"oracle_pos": "a", "oracle_neg": "b",
             "probe_minimo": "p", "route": "/r"},
            {"oracle_pos": "only"},
        ]
        out = classify_batch(batch, {})
        self.assertEqual([o["classe"] for o in out], ["A", "B"])

    def test_acceptance_mixed_hypotheses(self):
        """Acceptance: 4 hypotheses, mixed classes, budget rules hold."""
        hs = [
            {"id": "h1", "oracle_pos": "field present",
             "oracle_neg": "field absent", "probe_minimo": "GET /a",
             "route": "/a"},
            {"id": "h2", "oracle_pos": "200"},
            {"id": "h3", "probe_minimo": "POST /b", "route": "/b",
             "surface_fields": ["name", "price"]},
            {"id": "h4", "oracle_pos": "x", "oracle_neg": "y",
             "probe_minimo": "GET /c", "route": "/c"},
        ]
        out = classify_batch(hs, {}, "BB")
        # h1: both -> A; h2: oracle only -> B; h3: surface only -> B;
        # h4: both -> A.
        self.assertEqual([o["classe"] for o in out],
                         ["A", "B", "B", "A"])
        self.assertEqual([o["budget_ok"] for o in out],
                         [True, False, False, True])
        self.assertEqual(out[1]["max_requests"], 0)


if __name__ == "__main__":
    unittest.main()
