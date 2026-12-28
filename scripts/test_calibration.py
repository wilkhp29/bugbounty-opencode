#!/usr/bin/env python3
"""Tests for bb_calibration — Run 5 FASE 2 (>=6 tests + acceptance)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_calibration import (FINDING_BOOST, LOW_YIELD_THRESHOLD,
                             NEGATIVE_DECAY, learn_from_run, prior_for,
                             rag_feedback)


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


class TestCalibration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _seed(self, hyps, obs, finds):
        _write_jsonl(self.state / "hypotheses.jsonl", hyps)
        _write_jsonl(self.state / "observations.jsonl", obs)
        _write_jsonl(self.state / "findings.jsonl", finds)

    def test_premise_with_finding_gets_x2(self):
        self._seed(
            hyps=[{"fonte": "G1",
                   "premissa_do_autor": "role vem do servidor",
                   "evidencia_origem": "world:/api/x",
                   "domain": "auth"}],
            obs=[{"endpoint": "/api/x",
                  "evidencia_sanitizada": "GET /api/x -> 200, 100 bytes"}],
            finds=[{"route": "/api/x"}])
        table = learn_from_run(self.state)
        e = table["entries"]["G1|role vem do servidor"]
        self.assertEqual(e["findings"], 1)
        self.assertEqual(e["multiplier"], FINDING_BOOST)
        self.assertEqual(e["prior"], 0.99)  # capped

    def test_tested_negative_gets_x05(self):
        self._seed(
            hyps=[{"fonte": "G2", "premissa_do_autor": "invariante A",
                   "evidencia_origem": "world:/api/y",
                   "domain": "ecommerce"}],
            obs=[{"endpoint": "/api/y",
                  "evidencia_sanitizada": "GET /api/y -> 401, 80 bytes"}],
            finds=[])
        table = learn_from_run(self.state)
        e = table["entries"]["G2|invariante A"]
        self.assertEqual(e["tested_negative"], 1)
        self.assertEqual(e["multiplier"], NEGATIVE_DECAY)
        self.assertEqual(e["prior"], 0.25)

    def test_guard_blocked_counts_as_neither(self):
        self._seed(
            hyps=[{"fonte": "G1", "premissa_do_autor": "p",
                   "evidencia_origem": "world:/api/z",
                   "domain": "generic"}],
            obs=[{"endpoint": "/api/z",
                  "evidencia_sanitizada": "gate repeat_guard_disparado"}],
            finds=[])
        table = learn_from_run(self.state)
        e = table["entries"]["G1|p"]
        self.assertEqual(e["findings"], 0)
        self.assertEqual(e["tested_negative"], 0)
        self.assertEqual(e["multiplier"], 1.0)

    def test_low_yield_no_domain_after_5_failures(self):
        hyps, obs = [], []
        for i in range(LOW_YIELD_THRESHOLD):
            hyps.append({"fonte": "G1", "premissa_do_autor": "premissa fixa",
                         "evidencia_origem": f"world:/r{i}",
                         "domain": "auth"})
            obs.append({"endpoint": f"/r{i}",
                       "evidencia_sanitizada": f"GET /r{i} -> 500, 100 bytes"})
        self._seed(hyps, obs, finds=[])
        table = learn_from_run(self.state)
        e = table["entries"]["G1|premissa fixa"]
        self.assertTrue(e.get("low_yield_no_domain"))
        self.assertEqual(e["multiplier"], 0.1)
        self.assertEqual(e["prior"], 0.05)

    def test_prior_for_lookup(self):
        self._seed(
            hyps=[{"fonte": "G1", "premissa_do_autor": "p1",
                   "evidencia_origem": "world:/a", "domain": "g"}],
            obs=[{"endpoint": "/a",
                  "evidencia_sanitizada": "GET /a -> 401, 80 bytes"}],
            finds=[])
        table = learn_from_run(self.state)
        self.assertAlmostEqual(prior_for(table, "G1", "p1"), 0.25)
        self.assertEqual(prior_for(table, "G1", "unknown"), 0.5)
        self.assertEqual(prior_for(None, "G1", "p1"), 0.5)

    def test_calibration_json_persisted(self):
        self._seed(
            hyps=[{"fonte": "matriz", "premissa_do_autor": "m",
                   "evidencia_origem": "world:/m", "domain": "g"}],
            obs=[{"endpoint": "/m",
                  "evidencia_sanitizada": "GET /m -> 403, 80 bytes"}],
            finds=[])
        learn_from_run(self.state)
        p = self.state / "calibration.json"
        self.assertTrue(p.exists())
        table = json.loads(p.read_text())
        self.assertIn("matriz|m", table["entries"])

    def test_rag_feedback_plus_minus(self):
        from bb_rag_bridge import RagBridge
        bridge = RagBridge(self.state)
        bridge.insert({"id": "pat-good", "surface": "/api/x",
                       "category": "c", "technique": "t",
                       "maturity": "heuristic",
                       "summary": "/api/x GET provisional finding"})
        bridge.insert({"id": "pat-neg", "surface": "/api/y",
                       "category": "c", "technique": "t",
                       "maturity": "heuristic",
                       "summary": "/api/y GET provisional finding"})
        self._seed(
            hyps=[],
            obs=[{"endpoint": "/api/y",
                  "evidencia_sanitizada": "GET /api/y -> 401, 80 bytes"}],
            finds=[{"route": "/api/x"}])
        out = rag_feedback(self.state, bridge)
        self.assertGreaterEqual(out["plus"], 1)
        self.assertGreaterEqual(out["minus"], 1)
        scores = {p: e.score for p, e in bridge._scores.items()}
        self.assertGreater(scores["pat-good"], scores["pat-neg"])

    def test_acceptance_real_shaped_data(self):
        """Acceptance: shaped like the real run5 data — mixed outcomes
        produce a table that changes ranking (prior 0.99 vs 0.25 vs 0.05)."""
        hyps, obs, finds = [], [], []
        # 1 premise with finding
        hyps.append({"fonte": "G1", "premissa_do_autor": "premissa boa",
                     "evidencia_origem": "world:/hit", "domain": "auth"})
        obs.append({"endpoint": "/hit",
                    "evidencia_sanitizada": "GET /hit -> 200, 900 bytes"})
        finds.append({"route": "/hit"})
        # 1 premise tested-negative
        hyps.append({"fonte": "G2", "premissa_do_autor": "invariante m",
                     "evidencia_origem": "world:/neg", "domain": "auth"})
        obs.append({"endpoint": "/neg",
                    "evidencia_sanitizada": "GET /neg -> 401, 80 bytes"})
        # 1 premise 5x negative in same domain -> low yield
        for i in range(5):
            hyps.append({"fonte": "G1", "premissa_do_autor": "premissa morta",
                         "evidencia_origem": f"world:/dead{i}",
                         "domain": "auth"})
            obs.append({"endpoint": f"/dead{i}",
                        "evidencia_sanitizada":
                        f"GET /dead{i} -> 500, 100 bytes"})
        self._seed(hyps, obs, finds)
        table = learn_from_run(self.state)
        priors = {
            "boa": prior_for(table, "G1", "premissa boa"),
            "m": prior_for(table, "G2", "invariante m"),
            "morta": prior_for(table, "G1", "premissa morta"),
        }
        # Ranking changed: boa > m > morta (strict).
        self.assertGreater(priors["boa"], priors["m"])
        self.assertGreater(priors["m"], priors["morta"])


if __name__ == "__main__":
    unittest.main()
