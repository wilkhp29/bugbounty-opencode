#!/usr/bin/env python3
"""Tests for bb_observation_store + bb_memory — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_observation_store import (append_observation, count_observations,
                                  read_observations)
from bb_memory import Memory, skip_key


class TestObservationStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_append_and_read(self):
        append_observation(self.tmp.name, source="agent",
                           endpoint="/api/items/1", method="GET",
                           evidencia_sanitizada="200 ok")
        obs = read_observations(self.tmp.name)
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0]["endpoint"], "/api/items/1")

    def test_schema_fields(self):
        row = append_observation(self.tmp.name, source="agent",
                                 endpoint="/x", method="POST")
        for f in ("id", "timestamp_utc", "source", "endpoint", "method",
                  "evidencia_sanitizada", "ref_blob", "confidence"):
            self.assertIn(f, row)

    def test_append_only_grows(self):
        append_observation(self.tmp.name, source="a", endpoint="/1")
        append_observation(self.tmp.name, source="a", endpoint="/2")
        self.assertEqual(count_observations(self.tmp.name), 2)
        # First line unchanged.
        first = read_observations(self.tmp.name)[0]
        self.assertEqual(first["endpoint"], "/1")

    def test_method_uppercased(self):
        row = append_observation(self.tmp.name, source="a", endpoint="/x",
                                 method="post")
        self.assertEqual(row["method"], "POST")

    def test_ref_blob_optional(self):
        row = append_observation(self.tmp.name, source="a", endpoint="/x",
                                 ref_blob="blobs/abc.js")
        self.assertEqual(row["ref_blob"], "blobs/abc.js")

    def test_acceptance_roundtrip(self):
        """Acceptance: 3 observations -> count 3 -> read back identical."""
        for i in range(3):
            append_observation(self.tmp.name, source="agent",
                               endpoint=f"/e{i}", method="GET",
                               evidencia_sanitizada=f"obs {i}")
        self.assertEqual(count_observations(self.tmp.name), 3)
        obs = read_observations(self.tmp.name)
        self.assertEqual([o["endpoint"] for o in obs],
                         ["/e0", "/e1", "/e2"])


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mem = Memory(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_skip_key_deterministic(self):
        self.assertEqual(skip_key("/a", "GET", "A", "default"),
                         skip_key("/a", "GET", "A", "default"))
        self.assertNotEqual(skip_key("/a", "GET", "A", "default"),
                            skip_key("/a", "GET", "B", "default"))

    def test_record_and_check_skip(self):
        self.mem.record_skip("/api/x", "GET", "A", "default", "tried")
        self.assertTrue(self.mem.is_skipped("/api/x", "GET", "A", "default"))
        self.assertFalse(self.mem.is_skipped("/api/y", "GET", "A", "default"))

    def test_pattern_hit_miss(self):
        self.mem.record_pattern("p1", hit=True)
        self.mem.record_pattern("p1", hit=False)
        self.assertAlmostEqual(self.mem.pattern_success_rate("p1"), 0.5)

    def test_pattern_unknown_rate_zero(self):
        self.assertEqual(self.mem.pattern_success_rate("nope"), 0.0)

    def test_persistence_across_instances(self):
        self.mem.record_skip("/z", "POST", "B", "boundary")
        mem2 = Memory(self.tmp.name)
        self.assertTrue(mem2.is_skipped("/z", "POST", "B", "boundary"))

    def test_stats(self):
        self.mem.record_pattern("p1", hit=True)
        self.mem.record_skip("/s", "GET", "A", "default")
        stats = self.mem.stats()
        self.assertEqual(stats["patterns"], 1)
        self.assertEqual(stats["skips"], 1)

    def test_acceptance_second_run_no_repeat(self):
        """Acceptance: record skip in run 1; run 2 sees it skipped."""
        self.mem.record_skip("/dup", "GET", "A", "default", "already tried")
        mem2 = Memory(self.tmp.name)  # simulates 2nd run
        self.assertTrue(mem2.is_skipped("/dup", "GET", "A", "default"))
        # A fresh key is not skipped.
        self.assertFalse(mem2.is_skipped("/fresh", "GET", "A", "default"))


if __name__ == "__main__":
    unittest.main()
