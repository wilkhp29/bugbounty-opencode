#!/usr/bin/env python3
"""Tests for bb_scope_enforcer — >=6 tests + acceptance."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_scope_enforcer import (allowlist_from_scope, check_url,
                               load_targets)


def write_scope(tmp: str, body: str) -> str:
    p = Path(tmp) / "SCOPE.md"
    p.write_text(body)
    return str(p)


SCOPE_SAMPLE = """# SCOPE.md

## TARGETS
- http://localhost:3000
- https://app.example.org

## RULES
- budget: 50 req/run
"""


class TestScopeEnforcer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scope = write_scope(self.tmp.name, SCOPE_SAMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_targets_extracts_urls(self):
        urls = load_targets(self.scope)
        self.assertIn("http://localhost:3000", urls)
        self.assertIn("https://app.example.org", urls)

    def test_load_targets_empty_raises(self):
        scope = write_scope(self.tmp.name, "# SCOPE\n\nno targets here\n")
        with self.assertRaises(ValueError):
            load_targets(scope)

    def test_check_url_in_scope(self):
        out = check_url(self.scope, "http://localhost:3000/api/items/1")
        self.assertTrue(out["in_scope"])
        self.assertEqual(out["host"], "localhost:3000")

    def test_check_url_out_of_scope(self):
        out = check_url(self.scope, "http://evil.example.com/")
        self.assertFalse(out["in_scope"])
        self.assertIn("reason", out)

    def test_check_url_no_port_matches_any_port(self):
        # SCOPE has localhost:3000 exactly (netloc includes port).
        out = check_url(self.scope, "http://localhost:8080/")
        self.assertFalse(out["in_scope"])

    def test_allowlist_built_from_scope(self):
        al = allowlist_from_scope(self.scope)
        hosts = al._allowed_hosts()
        self.assertIn("localhost:3000", hosts)
        self.assertIn("app.example.org", hosts)

    def test_acceptance_scope_roundtrip(self):
        """Acceptance: parse SCOPE.md -> check URLs -> in/out consistent."""
        in_urls = ["http://localhost:3000/", "http://localhost:3000/a/b?x=1",
                   "https://app.example.org/login"]
        out_urls = ["http://localhost:9999/", "http://other.io/",
                    "ftp://localhost:3000/"]
        for u in in_urls:
            self.assertTrue(check_url(self.scope, u)["in_scope"], u)
        for u in out_urls:
            self.assertFalse(check_url(self.scope, u)["in_scope"], u)


if __name__ == "__main__":
    unittest.main()
