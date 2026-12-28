#!/usr/bin/env python3
"""test_run10.py — Run 10 unit tests: differential finding logic,
engine wiring, scoreboard parse fix."""
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_finding import DifferentialProbe, confirm_differential, reclassify_run10_provisionals
from run8_engine import AuthExecutor, engine_probe_actions, browser_dom_snapshot, check_xss_in_dom


class FindingLogicTests(unittest.TestCase):
    def test_bola_confirmed(self):
        p = DifferentialProbe(kind="bola", route="/api/X", method="GET",
                              identity="A", oracle_pos="200 owner data",
                              oracle_neg="401 non-owner", impacto="cross-user read",
                              reproducao="GET /api/X as A", pos_status=200,
                              neg_status=401)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_bola_candidate_when_same(self):
        p = DifferentialProbe(kind="bola", route="/api/X", method="GET",
                              identity="A", oracle_pos="200", oracle_neg="401",
                              impacto="i", reproducao="r", pos_status=200,
                              neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_no_control_never_confirmed(self):
        p = DifferentialProbe(kind="bola", route="/api/X", method="GET",
                              identity="A", oracle_pos="200", oracle_neg="401",
                              impacto="i", reproducao="r", pos_status=200,
                              neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_mass_assignment_confirmed_when_fields_differ(self):
        p = DifferentialProbe(kind="mass_assignment", route="/api/Users",
                              method="POST", identity="A",
                              oracle_pos="role=admin accepted",
                              oracle_neg="default role", impacto="priv esc",
                              reproducao="POST with role", pos_status=201,
                              neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_confirmed_on_raw_reflection(self):
        p = DifferentialProbe(kind="xss", route="/api/Feedbacks",
                              method="POST", identity="A",
                              oracle_pos="raw script", oracle_neg="encoded",
                              impacto="stored xss", reproducao="POST payload",
                              pos_status=201, neg_status=201,
                              pos_evidence="<script>alert(1)</script>",
                              neg_evidence="&lt;script&gt;")
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_sensitive_data_public_is_candidate(self):
        p = DifferentialProbe(kind="sensitive_data", route="/api/Products",
                              method="GET", identity="anon",
                              oracle_pos="200 catalog", oracle_neg="401",
                              impacto="i", reproducao="GET", pos_status=200,
                              neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_reclassify_18_provisionals(self):
        findings = [{"id": f"f{i}", "route": f"/api/X{i}", "method": "GET"}
                    for i in range(18)]
        r = reclassify_run10_provisionals(findings)
        self.assertEqual(r["candidate"], 18)
        self.assertEqual(r["confirmed"], 0)


class EngineWiringTests(unittest.TestCase):
    def test_engine_actions_have_controls(self):
        routes = ["/api/Addresss", "/api/BasketItems", "/api/Users"]
        actions = engine_probe_actions(routes, {"address": 1, "basket": 2})
        fontes = {a["fonte"] for a in actions}
        self.assertIn("engine-bola", fontes)
        self.assertIn("engine-compose", fontes)
        self.assertIn("engine-anomaly", fontes)
        self.assertIn("engine-race", fontes)
        for a in actions:
            self.assertIn("control", a)
            self.assertIn("probe_kind", a)

    def test_xss_dom_check(self):
        dom = "<div><script>alert('run10')</script></div>"
        r = check_xss_in_dom(dom)
        self.assertTrue(r["raw_payload_in_dom"])
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_dom_check_encoded(self):
        dom = "<div>&lt;script&gt;alert('run10')&lt;/script&gt;</div>"
        r = check_xss_in_dom(dom)
        self.assertFalse(r["raw_payload_in_dom"])

    def test_auth_executor_verdict_on_probe(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        calls = []

        def fake_http(path, method="GET", data=None, identity="anon"):
            calls.append((path, identity))
            if len(calls) == 1:
                return 200, json.dumps({"data": {"id": 1}})
            return 401, "{}"

        ex._http = fake_http
        action = {"route": "/api/Addresss", "method": "GET",
                  "identity": "A", "probe_kind": "bola", "control": "anon",
                  "oracle_pos": "200 owner", "oracle_neg": "401",
                  "impacto": "cross-user", "classe": "A", "limite": "default"}
        out = ex(action, {"verdict": "proceed"})
        self.assertEqual(out["verdict"], "confirmed")
        # Run 12: probe + control, plus the /rest/user/whoami identity proof
        # call added by runtime evidence persistence.
        self.assertEqual(calls[0][0], "/api/Addresss")
        self.assertEqual(calls[1][0], "/api/Addresss")
        self.assertGreaterEqual(len(calls), 2)
        self.assertTrue(all(c[0] == "/api/Addresss"
                            for c in calls[:2]))

    def test_scoreboard_snapshot_parses_wrapped(self):
        from run8_engine import scoreboard_snapshot
        with unittest.mock.patch("urllib.request.urlopen") as m:
            resp = unittest.mock.MagicMock()
            resp.read.return_value = json.dumps(
                {"status": "success",
                 "data": [{"id": 1, "solved": True},
                          {"id": 2, "solved": False}]}).encode()
            resp.__enter__ = lambda s: resp
            resp.__exit__ = lambda s, *a: False
            m.return_value = resp
            sb = scoreboard_snapshot()
            self.assertEqual(sb["total"], 2)
            self.assertEqual(sb["solved_count"], 1)


class BrowserTests(unittest.TestCase):
    def test_browser_dom_snapshot_returns_dom(self):
        # Uses real chromium; may be slow but bounded.
        import subprocess
        dom = browser_dom_snapshot("http://localhost:3000", timeout=30)
        self.assertIn("<html", dom.lower())


if __name__ == "__main__":
    unittest.main()
