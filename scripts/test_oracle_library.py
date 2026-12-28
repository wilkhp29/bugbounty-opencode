#!/usr/bin/env python3
"""Tests for bb_oracle_library — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_oracle_library import (ORACLE_CLASSES, ensure_oracles, get_oracle)


class TestOracleLibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_ensure_creates_file(self):
        ensure_oracles(self.tmp.name)
        self.assertTrue((Path(self.tmp.name) / "oracles.json").exists())

    def test_all_required_classes_present(self):
        required = {"authz", "input", "encoding", "csrf_origin", "upload",
                    "workflow", "api_schema", "disclosure", "business_logic"}
        self.assertTrue(required.issubset(set(ORACLE_CLASSES)))

    def test_oracle_entry_fields(self):
        o = get_oracle(self.tmp.name, "authz", "object")
        self.assertIsNotNone(o)
        for field in ("oracle_pos", "oracle_neg", "identidade_valida",
                      "o_que_nao_conta"):
            self.assertIn(field, o)
            self.assertTrue(isinstance(o[field], str) and o[field].strip())

    def test_get_oracle_unknown_class(self):
        self.assertIsNone(get_oracle(self.tmp.name, "nonexistent"))

    def test_get_oracle_unknown_sub(self):
        self.assertIsNone(get_oracle(self.tmp.name, "authz", "nope"))

    def test_idempotent_seed(self):
        ensure_oracles(self.tmp.name)
        first = (Path(self.tmp.name) / "oracles.json").read_text()
        ensure_oracles(self.tmp.name)
        second = (Path(self.tmp.name) / "oracles.json").read_text()
        self.assertEqual(first, second)

    def test_acceptance_full_library_walk(self):
        """Acceptance: every class has >=1 oracle with all 4 fields."""
        lib = ensure_oracles(self.tmp.name)
        for classe, subs in lib["classes"].items():
            self.assertGreaterEqual(len(subs), 1, classe)
            for sub, oracle in subs.items():
                for field in ("oracle_pos", "oracle_neg",
                              "identidade_valida", "o_que_nao_conta"):
                    self.assertIn(field, oracle, f"{classe}/{sub}/{field}")


if __name__ == "__main__":
    unittest.main()
