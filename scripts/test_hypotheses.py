#!/usr/bin/env python3
"""Tests for bb_hypotheses (G4) — >=6 tests + acceptance."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_hypotheses import (VALID_FONTES, make_hypothesis,
                           validate_hypothesis, append_hypothesis,
                           read_hypotheses, g1_feedback)


class TestHypotheses(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _base(self, **over):
        base = {
            "premissa_do_autor": "O autor assume que quantity é positivo.",
            "raciocinio": "Assunção não verificada. Probe testa quantity "
                          "negativa. Oracles distinguem aceitação por design.",
            "fonte": "G1",
            "evidencia_origem": "matrix:/api/cart",
            "oracle_pos": "quantity negativa aceita",
            "oracle_neg": "quantity negativa rejeitada",
            "impacto": 3,
            "probe_minimo": "POST /api/cart {quantity: -1}",
        }
        base.update(over)
        return make_hypothesis(**base)

    def test_valid_hypothesis(self):
        h = self._base()
        problems = validate_hypothesis(h)
        self.assertEqual(problems, [])

    def test_missing_trace_rejected(self):
        with self.assertRaises(ValueError):
            make_hypothesis(premissa_do_autor="x", raciocinio="",
                            fonte="G1", evidencia_origem="e",
                            oracle_pos="p", oracle_neg="n", impacto=3,
                            probe_minimo="m")

    def test_invalid_fonte_rejected(self):
        with self.assertRaises(ValueError):
            make_hypothesis(premissa_do_autor="x", raciocinio="r r r.",
                            fonte="G9", evidencia_origem="e",
                            oracle_pos="p", oracle_neg="n", impacto=3,
                            probe_minimo="m")

    def test_all_fontes_valid(self):
        for f in VALID_FONTES:
            h = self._base(fonte=f)
            self.assertEqual(validate_hypothesis(h), [])

    def test_impacto_range(self):
        h = self._base(impacto=7)
        self.assertIn("impacto must be int 1..5",
                      validate_hypothesis(h))

    def test_append_and_read(self):
        h = self._base()
        append_hypothesis(self.tmp.name, h)
        hs = read_hypotheses(self.tmp.name)
        self.assertEqual(len(hs), 1)
        self.assertEqual(hs[0]["id"], h["id"])

    def test_append_rejects_invalid(self):
        with self.assertRaises(ValueError):
            append_hypothesis(self.tmp.name, {"id": "x"})

    def test_g1_feedback_file(self):
        h = self._base()
        res = g1_feedback(self.tmp.name, [h])
        self.assertTrue(Path(res["path"]).exists())
        self.assertEqual(res["reviewed"], 1)

    def test_acceptance_full_schema(self):
        """Acceptance: hypothesis with all 11 fields, valid, persisted."""
        h = self._base(fonte="G2", impacto=4,
                       retrieved_patterns=["p1", "p2"])
        append_hypothesis(self.tmp.name, h)
        hs = read_hypotheses(self.tmp.name)
        row = hs[0]
        for f in ("id", "premissa_do_autor", "raciocinio", "fonte",
                  "evidencia_origem", "oracle_pos", "oracle_neg", "impacto",
                  "probe_minimo", "status", "retrieved_patterns"):
            self.assertIn(f, row)
        self.assertEqual(row["fonte"], "G2")
        self.assertEqual(row["retrieved_patterns"], ["p1", "p2"])


if __name__ == "__main__":
    unittest.main()
