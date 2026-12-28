#!/usr/bin/env python3
"""Tests for bb_intent_extract (G2) — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_intent_extract import (extract_wb, infer_bb, save_wb, save_bb,
                               g2_prior_multiplier)


class TestIntentExtract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_wb_extracts_fields(self):
        routes = [{"route": "/api/x", "method": "POST",
                   "name": "create", "doc": "Create resource",
                   "validations_present": ["schema"],
                   "validations_absent": ["rate limit"],
                   "invariants_expected": ["one per user"],
                   "invariants_unchecked": ["rate limit"]}]
        out = extract_wb(routes)
        self.assertEqual(len(out), 1)
        e = out[0]
        for f in ("route", "method", "intencao_declarada",
                  "validacao_presente", "validacao_ausente",
                  "invariante_esperada", "invariante_nao_checada",
                  "hipotese_seed"):
            self.assertIn(f, e)
        self.assertEqual(e["intencao_declarada"]["nome"], "create")

    def test_wb_hypothesis_from_delta(self):
        routes = [{"route": "/a", "method": "GET",
                   "invariants_expected": ["only owner sees"],
                   "invariants_unchecked": []}]
        out = extract_wb(routes)
        seed = out[0]["hipotese_seed"]
        self.assertEqual(seed["fonte"], "G2")
        self.assertIn("only owner sees", seed["premissa_do_autor"])

    def test_wb_delta_excludes_unchecked(self):
        routes = [{"route": "/b", "method": "PUT",
                   "invariants_expected": ["x", "y"],
                   "invariants_unchecked": ["y"]}]
        out = extract_wb(routes)
        # Delta should be x (y is unchecked, so not in the delta hypothesis).
        self.assertIn("x", out[0]["hipotese_seed"]["premissa_do_autor"])

    def test_bb_infers_invariant(self):
        obs = [{"endpoint": "/api/y", "method": "POST",
                "behavior_reject": ["empty body"],
                "behavior_accept": ["any price"]}]
        out = infer_bb(obs)
        self.assertEqual(len(out), 1)
        self.assertIn("rejeita empty body", out[0]["invariante_inferida"])
        self.assertEqual(out[0]["hipotese"]["fonte"], "G2")

    def test_bb_empty_observations(self):
        out = infer_bb([])
        self.assertEqual(out, [])

    def test_save_wb_creates_file(self):
        routes = [{"route": "/z", "method": "GET"}]
        res = save_wb(self.tmp.name, routes)
        self.assertTrue(Path(res["path"]).exists())
        data = json.loads(Path(res["path"]).read_text())
        self.assertEqual(len(data), 1)

    def test_save_bb_creates_file(self):
        obs = [{"endpoint": "/w", "method": "GET"}]
        res = save_bb(self.tmp.name, obs)
        self.assertTrue(Path(res["path"]).exists())

    def test_g2_prior_multiplier(self):
        self.assertEqual(g2_prior_multiplier(), 1.5)

    def test_acceptance_wb_then_bb(self):
        """Acceptance: WB extract + BB infer both produce G2 hypotheses."""
        routes = [{"route": "/api/cart", "method": "POST",
                   "name": "add to cart",
                   "invariants_expected": ["quantity >= 1"],
                   "invariants_unchecked": ["quantity <= stock"]}]
        w = save_wb(self.tmp.name, routes)
        self.assertEqual(w["count"], 1)
        obs = [{"endpoint": "/api/cart", "method": "POST",
                "behavior_reject": ["quantity=0"],
                "behavior_accept": ["quantity=1000"]}]
        b = save_bb(self.tmp.name, obs)
        self.assertEqual(b["count"], 1)
        # Both files exist and are valid JSON.
        wb = json.loads(Path(w["path"]).read_text())
        bb = json.loads(Path(b["path"]).read_text())
        self.assertEqual(wb[0]["hipotese_seed"]["fonte"], "G2")
        self.assertEqual(bb[0]["hipotese"]["fonte"], "G2")


if __name__ == "__main__":
    unittest.main()
