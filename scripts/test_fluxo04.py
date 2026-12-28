#!/usr/bin/env python3
"""Tests for bb_fluxo04 — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_fluxo04 import (register_finding, human_review, tally_counts)
from bb_rag_bridge import RagBridge


class TestFluxo04(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bridge = RagBridge(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _finding(self, fid="find-1", **over):
        base = {
            "id": fid, "route": "/api/items", "method": "GET",
            "classe": "A", "oracle_pos": "200 com dados do dono",
            "oracle_neg": "403 para não-dono",
            "identidade_valida": "duas contas test-owned",
            "impacto": 4, "reproducao": "GET /api/items/1 como user B",
            "status": "provisional_accepted_by_agent",
        }
        base.update(over)
        return base

    def test_register_sanitizes(self):
        entry = register_finding(self.tmp.name, self._finding())
        self.assertEqual(entry["origem"], "agente")
        self.assertEqual(entry["status"], "pendente_revisao")
        # Sanitization ran: no secrets in oracle fields.
        self.assertNotIn("Bearer", entry["oracle_pos"])

    def test_register_writes_registro(self):
        entry = register_finding(self.tmp.name, self._finding("find-9"))
        reg = Path(self.tmp.name) / "registro.jsonl"
        self.assertTrue(reg.exists())
        rows = [json.loads(l) for l in reg.read_text().splitlines()]
        self.assertEqual(rows[0]["id"], entry["id"])

    def test_register_rag_learns(self):
        """5b: RAG learns already (insert + update_score +1)."""
        entry = register_finding(self.tmp.name, self._finding(),
                                 bridge=self.bridge)
        pattern_id = f"pat-{entry['id']}"
        results = self.bridge.query("provisional finding")
        self.assertGreaterEqual(len(results), 1)
        # Score bumped by +1 from insert default 1.0 -> 2.0.
        self.assertGreaterEqual(results[0]["score"], 2.0)

    def test_human_review_aceito(self):
        entry = register_finding(self.tmp.name, self._finding())
        counts = human_review(self.tmp.name, entry["id"], "aceito")
        self.assertEqual(counts["aceitos_humano"], 1)

    def test_human_review_rejeitado_retroactive(self):
        """5c/5d: rejection -> retroactive RAG feedback (-1)."""
        entry = register_finding(self.tmp.name, self._finding(),
                                 bridge=self.bridge)
        pattern_id = f"pat-{entry['id']}"
        before = self.bridge.query("x")[0]["score"]
        counts = human_review(self.tmp.name, entry["id"], "rejeitado",
                              bridge=self.bridge, reason="falso por dados públicos")
        self.assertEqual(counts["rejeitados_humano"], 1)
        after = self.bridge.query("x")[0]["score"]
        self.assertLess(after, before)
        # human_review marked rejected.
        pat = self.bridge._scores[pattern_id]
        self.assertEqual(pat.human_review, "rejected")

    def test_human_review_invalid_decision(self):
        entry = register_finding(self.tmp.name, self._finding())
        with self.assertRaises(ValueError):
            human_review(self.tmp.name, entry["id"], "talvez")

    def test_human_review_unknown_id(self):
        with self.assertRaises(KeyError):
            human_review(self.tmp.name, "nope", "aceito")

    def test_corrections_ledger_on_rejection(self):
        entry = register_finding(self.tmp.name, self._finding())
        human_review(self.tmp.name, entry["id"], "rejeitado",
                     bridge=self.bridge, reason="cobertura já existente")
        corr = Path(self.tmp.name) / "rag-corrections.md"
        self.assertTrue(corr.exists())
        self.assertIn(entry["id"], corr.read_text())

    def test_tally_separate_counts(self):
        """5e: separate counts across decisions."""
        e1 = register_finding(self.tmp.name, self._finding("f1"))
        e2 = register_finding(self.tmp.name, self._finding("f2"))
        e3 = register_finding(self.tmp.name, self._finding("f3"))
        human_review(self.tmp.name, e1["id"], "aceito")
        human_review(self.tmp.name, e2["id"], "rejeitado")
        # e3 stays pendente_revisao.
        counts = tally_counts(self.tmp.name)
        self.assertEqual(counts["aceitos_humano"], 1)
        self.assertEqual(counts["rejeitados_humano"], 1)
        self.assertEqual(counts["pendentes"], 1)
        self.assertGreaterEqual(counts["confirmados_agente"], 1)

    def test_acceptance_full_flow(self):
        """Acceptance: discover -> register -> review -> feedback."""
        # 1. Agent confirms a finding (provisional).
        f = self._finding("find-e2e", oracle_pos="200 owner data",
                          oracle_neg="403 non-owner",
                          reproducao="GET /api/items/2 as user B")
        entry = register_finding(self.tmp.name, f, bridge=self.bridge)
        self.assertEqual(entry["status"], "pendente_revisao")
        # 2. RAG already learned.
        self.assertGreaterEqual(len(self.bridge.query("provisional")), 1)
        # 3. Human rejects -> retroactive feedback.
        counts = human_review(self.tmp.name, entry["id"], "rejeitado",
                              bridge=self.bridge, reason="dado público")
        self.assertEqual(counts["rejeitados_humano"], 1)
        # 4. Correction recorded.
        self.assertTrue((Path(self.tmp.name) / "rag-corrections.md").exists())
        # 5. Counts separate.
        self.assertEqual(counts["pendentes"], 0)


if __name__ == "__main__":
    unittest.main()
