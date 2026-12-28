#!/usr/bin/env python3
"""test_run9_blind.py — offline tests for Run 9 blind mode."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent))

import run9_blind


def _mock_response(status, body):
    m = MagicMock()
    m.status = status
    m.read = lambda n=-1: body if isinstance(body, bytes) else body.encode()
    m.__enter__ = lambda s: m
    m.__exit__ = lambda s, *a: False
    return m


def _mock_urlopen_sequence():
    """Login A (register+login), login B (register+login), provision address,
    provision basket, main.js, then baseline probes (200), then post-run
    scoreboard."""
    responses = [
        # Login A: register, then login
        _mock_response(201, json.dumps({"id": 33})),
        _mock_response(200, json.dumps(
            {"authentication": {"token": "tokA"}})),
        # Login B: register, then login
        _mock_response(201, json.dumps({"id": 34})),
        _mock_response(200, json.dumps(
            {"authentication": {"token": "tokB"}})),
        # Provision address, provision basket
        _mock_response(201, json.dumps({"id": 1})),
        _mock_response(201, json.dumps({"id": 2})),
        # main.js bundle
        _mock_response(200, '"/api/Users" "/rest/admin" "/api/Products"'),
    ]
    responses += [_mock_response(200, "{}")] * 30
    responses.append(_mock_response(200, json.dumps(
        {"data": [{"id": 1, "solved": True}]})))
    return responses


class BlindModeTests(unittest.TestCase):
    def _urlopen(self, req, timeout=10):
        url = getattr(req, "full_url", str(req))
        if url.endswith("/api/Challenges"):
            return _mock_response(200, json.dumps(
                {"data": [{"id": 1, "solved": True}]}))
        return next(self._seq)

    def _run_with_mocks(self):
        self._seq = iter(_mock_urlopen_sequence())
        with tempfile.TemporaryDirectory() as td:
            with patch.object(run9_blind, "STATE", Path(td)):
                with patch.object(run9_blind.urllib.request, "urlopen",
                                  side_effect=self._urlopen):
                    with patch.object(run9_blind, "run_loop") as mock_loop:
                        mock_loop.return_value = {
                            "iterations": 0, "requests_used": 0,
                            "findings": 0, "observations": 0,
                            "stop_reason": "test", "saturated": False,
                            "g_sources": {}}
                        mock_loop.side_effect = None
                        code = run9_blind.main()
                        world = json.loads((Path(td) / "world.json").read_text())
                        summary_path = (Path(td) / "run11-blind-summary.json")
                        if not summary_path.exists():
                            summary_path = Path(td) / "run9-summary.json"
                        summary = json.loads(summary_path.read_text())
            return code, world, summary

    def test_blind_flags_in_world(self):
        code, world, summary = self._run_with_mocks()
        self.assertEqual(code, 0)
        self.assertTrue(world.get("blind_mode"))
        self.assertIn("anti_overfit", world)

    def test_routes_extracted_from_bundle(self):
        _, world, _ = self._run_with_mocks()
        self.assertIn("/api/Users", world["routes"])
        self.assertIn("/rest/admin", world["routes"])
        self.assertIn("/api/Products", world["routes"])

    def test_engine_actions_present(self):
        _, world, _ = self._run_with_mocks()
        fontes = {a.get("fonte") for a in world.get("engine_actions", [])}
        self.assertIn("engine-bola", fontes)
        self.assertIn("engine-mass-assignment", fontes)
        self.assertIn("engine-business-logic", fontes)
        self.assertIn("engine-payload-xss", fontes)
        self.assertIn("engine-sensitive-data", fontes)

    def test_scoreboard_consulted_only_after_run(self):
        _, _, summary = self._run_with_mocks()
        # Retrospective scoreboard read after run: solved_ids present.
        sb = summary.get("scoreboard_retrospective", {})
        self.assertEqual(sb.get("total"), 1)
        self.assertEqual(sb.get("solved_ids"), [1])
        self.assertIn("Scoreboard consulted only after run_loop returned.",
                      summary.get("anti_overfit_evidence", ""))

    def test_test_owned_provisioned(self):
        _, world, _ = self._run_with_mocks()
        self.assertEqual(world["test_owned"]["address"], 1)
        self.assertEqual(world["test_owned"]["basket"], 2)

    def test_route_extraction_regex(self):
        bundle = '"/api/Foo" \'/rest/bar-baz/\' "/ignored"'
        routes = sorted(set(re.findall(
            r'["\'](/(?:api|rest)/[A-Za-z0-9_/\-]*)["\']', bundle)))
        self.assertEqual(routes, ["/api/Foo", "/rest/bar-baz/"])


if __name__ == "__main__":
    unittest.main()
