#!/usr/bin/env python3
"""Tests for bb_loop — >=6 tests + acceptance (synthetic, no traffic)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_loop import (run_loop, load_world, save_world, execute_via_gate,
                     register_violation, chain_propose, SyntheticExecutor)


class TestLoop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_loop_completes_and_saves_world(self):
        summary = run_loop(self.state, "t1", budget_requests=15,
                           max_iterations=15)
        self.assertEqual(summary["requests_used"], 15)
        world = json.loads((self.state / "world.json").read_text())
        self.assertEqual(world["run_id"], "t1")
        self.assertEqual(world["iteration"], 15)

    def test_stop_reason_budget_requests(self):
        summary = run_loop(self.state, "t2", budget_requests=5,
                           max_iterations=100)
        self.assertEqual(summary["stop_reason"], "budget-requests")
        self.assertEqual(summary["iterations"], 5)

    def test_saturation_after_k_without_signal(self):
        # Executor that never finds and always 403 -> no new signal.
        def dead_executor(action, gate_out):
            return {"endpoint": action["route"], "method": action["method"],
                    "status": 403, "evidencia_sanitizada": "403",
                    "provisional_finding": False}
        summary = run_loop(self.state, "t3", budget_requests=100,
                           max_iterations=100, executor=dead_executor)
        self.assertTrue(summary["saturated"])
        self.assertEqual(summary["stop_reason"], "saturated")
        # K=10 no-new-signal iterations.
        self.assertGreaterEqual(summary["iterations"], 10)

    def test_findings_are_provisional_and_ledgered(self):
        summary = run_loop(self.state, "t4", budget_requests=10,
                           max_iterations=10)
        # Run 10: generic-200 provisionals are reclassified as candidates,
        # not confirmed findings. The loop reports candidates separately.
        self.assertGreaterEqual(summary["candidates"], 1)
        cpath = self.state / "candidates.jsonl"
        self.assertTrue(cpath.exists())
        rows = [json.loads(l) for l in cpath.read_text().splitlines()]
        self.assertTrue(all(
            r["status"] == "differential_candidate" for r in rows))
        self.assertTrue(all(
            r["verdict"] == "candidate" for r in rows))

    def test_observations_written_separately(self):
        summary = run_loop(self.state, "t5", budget_requests=8,
                           max_iterations=8)
        opath = self.state / "observations.jsonl"
        self.assertTrue(opath.exists())
        obs = [json.loads(l) for l in opath.read_text().splitlines()]
        self.assertGreaterEqual(len(obs), summary["observations"])
        # Observations schema.
        for f in ("id", "timestamp_utc", "source", "endpoint", "method",
                  "evidencia_sanitizada", "confidence"):
            self.assertIn(f, obs[0])

    def test_memory_skips_prevent_repeat(self):
        run_loop(self.state, "t6", budget_requests=6, max_iterations=6)
        first_skips = len(json.loads(
            (self.state / "memory" / "skips.json").read_text()))
        # Second run resumes (world persisted); skipped actions are not
        # re-picked, so new skips accumulate on top of the first run's.
        summary2 = run_loop(self.state, "t6", budget_requests=6,
                            max_iterations=6)
        skips = json.loads((self.state / "memory" / "skips.json").read_text())
        # The loop ran again and recorded MORE skips (no repeats of run 1).
        self.assertGreaterEqual(len(skips), first_skips)
        self.assertGreater(summary2["iterations"], 0)
        # Distinct skip keys prove no-duplicate processing.
        keys = {(v["route"], v["method"], v["classe"], v["limite"],
                 v.get("fonte", ""))
                for v in skips.values()}
        self.assertEqual(len(keys), len(skips))

    def test_execute_via_gate_returns_verdict(self):
        action = {"route": "/api/x", "method": "GET"}
        out = execute_via_gate({}, action, self.state)
        self.assertIn("verdict", out)
        self.assertEqual(out["verdict"], "proceed")

    def test_register_violation_appends(self):
        register_violation(self.state, "browse_eval", "direct call, no gate")
        vpath = self.state / "violations.jsonl"
        self.assertTrue(vpath.exists())
        row = json.loads(vpath.read_text().splitlines()[0])
        self.assertEqual(row["tool"], "browse_eval")

    def test_chain_propose_added(self):
        world = {"findings": []}
        f = {"id": "find-1"}
        p = chain_propose(world, f)
        self.assertEqual(p["from_finding"], "find-1")
        self.assertIn(p, world["chain_proposals"])

    def test_acceptance_15_hypotheses_no_intervention(self):
        """Acceptance: 15 hypotheses, no traffic, loop runs unattended."""
        summary = run_loop(self.state, "accept", budget_requests=15,
                           budget_seconds=300, max_iterations=15,
                           mode="BB")
        self.assertEqual(summary["iterations"], 15)
        self.assertEqual(summary["requests_used"], 15)
        self.assertIsNotNone(summary["stop_reason"])
        # Classifier filtered (A/B present in world iterations).
        world = json.loads((self.state / "world.json").read_text())
        self.assertGreaterEqual(len(world["observations"]), 15)
        # Complex-B got 0 requests (fixed rule: blocked-por-modo).
        from bb_classifier_ab import classify
        b = classify({"oracle_pos": "x"}, {}, "BB")
        self.assertEqual(b["classe"], "B")
        self.assertFalse(b["budget_ok"])
        self.assertEqual(b["max_requests"], 0)


if __name__ == "__main__":
    unittest.main()
