#!/usr/bin/env python3
"""Tests for bb_adversarial_intent (G1) — >=6 tests + acceptance."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_adversarial_intent import (G1_QUESTIONS, g1_hypotheses,
                                   g1_questions)


class TestAdversarialIntent(unittest.TestCase):
    def test_ten_questions(self):
        self.assertEqual(len(G1_QUESTIONS), 10)
        self.assertEqual(len(g1_questions()), 10)

    def test_question_fields(self):
        for q in G1_QUESTIONS:
            for f in ("id", "pergunta", "probe_minimo", "oracle_pos",
                      "oracle_neg", "impacto_estimado"):
                self.assertIn(f, q)

    def test_hypothesis_fields(self):
        hs = g1_hypotheses("/api/items", "GET", "ecommerce")
        self.assertEqual(len(hs), 10)
        for h in hs:
            for f in ("premissa_do_autor", "probe_minimo", "oracle_pos",
                      "oracle_neg", "impacto_estimado", "reasoning_trace",
                      "fonte", "route", "method", "domain", "status"):
                self.assertIn(f, h)
            self.assertEqual(h["fonte"], "G1")
            self.assertEqual(h["status"], "proposed")

    def test_reasoning_trace_2_3_sentences(self):
        hs = g1_hypotheses("/api/x", "POST")
        for h in hs:
            sentences = [s for s in h["reasoning_trace"].split(". ") if s.strip()]
            self.assertGreaterEqual(len(sentences), 2)
            self.assertLessEqual(len(sentences), 3)

    def test_ids_unique_per_route(self):
        hs = g1_hypotheses("/api/a", "GET")
        ids = [h["id"] for h in hs]
        self.assertEqual(len(ids), len(set(ids)))

    def test_ids_differ_across_routes(self):
        a = g1_hypotheses("/api/a", "GET")
        b = g1_hypotheses("/api/b", "GET")
        self.assertNotEqual(a[0]["id"], b[0]["id"])

    def test_acceptance_g1_hypotheses_complete(self):
        """Acceptance: 10 G1 hypotheses, all fields, valid oracles."""
        hs = g1_hypotheses("/api/checkout", "POST", "ecommerce")
        self.assertEqual(len(hs), 10)
        for h in hs:
            self.assertTrue(h["oracle_pos"].strip())
            self.assertTrue(h["oracle_neg"].strip())
            self.assertTrue(h["probe_minimo"].strip())
            self.assertGreaterEqual(h["impacto_estimado"], 1)
            self.assertLessEqual(h["impacto_estimado"], 5)
            # Each premissa_do_autor is an author-assumption question.
            self.assertTrue(h["premissa_do_autor"].endswith("?"))


if __name__ == "__main__":
    unittest.main()
