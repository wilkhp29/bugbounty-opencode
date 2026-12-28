#!/usr/bin/env python3
"""Tests for bb_scorer — >=6 tests + acceptance."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_scorer import (curiosity_ucb, p_vuln, score, novelty_bonus)


class TestScorer(unittest.TestCase):
    def test_default_score(self):
        # p=0.5, imp=3, cost=1, novel=False(1.0), ucb with total=1,tried=0
        out = score({}, total_tried=1, tried_in_class=0)
        expected = 0.5 * 3 * 1.0 * 1.0 * math.sqrt(math.log(2))
        self.assertAlmostEqual(out["score"], round(expected, 4), places=3)

    def test_impact_monotonic(self):
        low = score({"impacto": 1})["score"]
        high = score({"impacto": 5})["score"]
        self.assertGreater(high, low)

    def test_cost_inverse(self):
        cheap = score({"custo": 1})["score"]
        expensive = score({"custo": 4})["score"]
        self.assertGreater(cheap, expensive)
        self.assertAlmostEqual(cheap / expensive, 4.0, places=2)

    def test_novelty_bonus(self):
        self.assertEqual(novelty_bonus(True), 1.3)
        self.assertEqual(novelty_bonus(False), 1.0)
        novel = score({"id": "n"}, novel=True)["score"]
        plain = score({"id": "n"}, novel=False)["score"]
        self.assertGreater(novel, plain)

    def test_ucb_untried_class_gets_max(self):
        u = curiosity_ucb(10, 0)
        self.assertAlmostEqual(u, math.sqrt(math.log(11)), places=4)

    def test_ucb_frequently_tried_lower(self):
        rarely = curiosity_ucb(10, 1)
        often = curiosity_ucb(10, 8)
        self.assertGreater(rarely, often)

    def test_p_vuln_clamped(self):
        self.assertLessEqual(p_vuln({"p_vuln": 5.0}), 0.99)
        self.assertGreaterEqual(p_vuln({"p_vuln": -1.0}), 0.01)

    def test_impact_clamped(self):
        # impacto > 5 clamps to 5; negative clamps to 1.
        self.assertEqual(score({"impacto": 9})["components"]["impacto"], 5)
        self.assertEqual(score({"impacto": -3})["components"]["impacto"], 1)

    def test_rank_orders_by_score(self):
        from bb_scorer import rank
        hs = [
            {"id": "low", "impacto": 1, "p_vuln": 0.2},
            {"id": "high", "impacto": 5, "p_vuln": 0.9},
        ]
        out = rank(hs)
        self.assertEqual(out[0]["id"], "high")
        self.assertEqual(out[1]["id"], "low")

    def test_acceptance_score_formula(self):
        """Acceptance: score == p * impacto * 1/custo * novelty * ucb."""
        h = {"p_vuln": 0.6, "impacto": 4, "custo": 2}
        out = score(h, novel=True, total_tried=20, tried_in_class=5)
        expected = 0.6 * 4 * (1 / 2) * 1.3 * math.sqrt(math.log(20) / 5)
        self.assertAlmostEqual(out["score"], round(expected, 4), places=3)
        c = out["components"]
        self.assertEqual(c["p_vuln"], 0.6)
        self.assertEqual(c["impacto"], 4)
        self.assertEqual(c["custo"], 2)
        self.assertEqual(c["novelty_bonus"], 1.3)


if __name__ == "__main__":
    unittest.main()
