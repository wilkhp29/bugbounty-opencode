#!/usr/bin/env python3
"""Tests for bb_domains (G3) — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_domains import (DOMAINS, detect_domain, ensure_domain,
                        ensure_unknown, propose_invariants)


class TestDomains(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_five_domains_defined(self):
        for d in ("ecommerce", "saas", "fintech", "auth", "generic"):
            self.assertIn(d, DOMAINS)

    def test_invariant_fields(self):
        for domain, invs in DOMAINS.items():
            for inv in invs:
                for f in ("nome", "descricao", "onde_se_aplica",
                          "como_testar", "oracle_pos", "oracle_neg",
                          "premissa_do_autor"):
                    self.assertIn(f, inv, f"{domain}/{inv.get('nome')}")

    def test_detect_ecommerce(self):
        self.assertEqual(
            detect_domain(["/cart", "/checkout", "/orders"]), "ecommerce")

    def test_detect_fintech(self):
        self.assertEqual(
            detect_domain(["/balance", "/transfer", "/withdraw"]), "fintech")

    def test_detect_fallback_generic(self):
        self.assertEqual(detect_domain(["/foo", "/bar"]), "generic")

    def test_ensure_domain_creates_file(self):
        res = ensure_domain(self.tmp.name, "ecommerce")
        self.assertEqual(res["domain"], "ecommerce")
        path = Path(self.tmp.name) / "domains" / "ecommerce.json"
        self.assertTrue(path.exists())
        self.assertGreaterEqual(len(res["invariantes"]), 5)

    def test_ensure_unknown(self):
        res = ensure_unknown(self.tmp.name)
        path = Path(self.tmp.name) / "domains" / "unknown.json"
        self.assertTrue(path.exists())
        self.assertGreaterEqual(len(res["invariantes"]), 1)

    def test_propose_invariants_count(self):
        invs = propose_invariants("fintech", 3)
        self.assertEqual(len(invs), 3)

    def test_acceptance_detect_then_load(self):
        """Acceptance: detect domain -> load its invariants."""
        routes = ["/api/cart", "/api/checkout", "/api/orders", "/api/coupon"]
        domain = detect_domain(routes)
        self.assertEqual(domain, "ecommerce")
        d = ensure_domain(self.tmp.name, domain)
        names = [i["nome"] for i in d["invariantes"]]
        self.assertIn("cupom", names)
        self.assertIn("estoque", names)


if __name__ == "__main__":
    unittest.main()
