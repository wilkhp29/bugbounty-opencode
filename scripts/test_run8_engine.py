#!/usr/bin/env python3
"""test_run8_engine.py — offline unit tests for Run 8 offensive engines."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).parent))

from run8_engine import AuthExecutor, scoreboard_snapshot, compose_hypothesis, detect_anomaly


class EngineTests(unittest.TestCase):
    def test_login_stores_token_in_memory(self):
        ex = AuthExecutor()
        with patch.object(ex, "_http") as mock_http:
            mock_http.side_effect = [
                (201, "{}"),  # register
                (200, json.dumps({"authentication": {"token": "jwt-a"}})),  # login
            ]
            ok = ex.login("A")
            self.assertTrue(ok)
            self.assertEqual(ex.tokens["A"], "jwt-a")

    def test_probe_kind_mass_assignment_sends_body(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        with patch.object(ex, "_http") as mock_http:
            mock_http.return_value = (200, "{}")
            action = {"route": "/api/Users", "method": "POST",
                      "probe_kind": "mass_assignment", "identity": "A"}
            ex(action, {"verdict": "proceed"})
            # Run 10: executor makes 2 calls (probe + negative control);
            # assert on the probe call.
            args, kwargs = mock_http.call_args_list[0]
            self.assertEqual(args[2]["role"], "admin")
            self.assertEqual(args[2]["isAdmin"], True)
            # Control call (2nd) must not carry privileged fields.
            ctl_args, _ = mock_http.call_args_list[1]
            self.assertNotIn("role", ctl_args[2] or {})

    def test_probe_kind_business_logic_negative_quantity(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        with patch.object(ex, "_http") as mock_http:
            mock_http.return_value = (200, "{}")
            action = {"route": "/api/BasketItems", "method": "POST",
                      "probe_kind": "business_logic", "identity": "A"}
            ex(action, {"verdict": "proceed"})
            # Run 10: executor makes 2 calls (probe + negative control);
            # assert on the probe call.
            args, kwargs = mock_http.call_args_list[0]
            self.assertEqual(args[2]["quantity"], -1)
            self.assertEqual(args[2]["price"], -999)
            # Control call (2nd) must use normal values.
            ctl_args, _ = mock_http.call_args_list[1]
            self.assertEqual(ctl_args[2]["quantity"], 1)

    def test_provision_stores_test_owned_id(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        with patch.object(ex, "_http") as mock_http:
            mock_http.return_value = (201, json.dumps({"id": 42}))
            oid = ex.provision("Addresss", {"country": "BR"})
            self.assertEqual(oid, 42)
            self.assertEqual(ex.test_owned["Addresss"], 42)

    def test_baseline_recorded_on_first_observation(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        with patch.object(ex, "_http") as mock_http:
            mock_http.return_value = (200, "x" * 100)
            action = {"route": "/api/Products", "method": "GET", "identity": "A"}
            ex(action, {"verdict": "proceed"})
            self.assertIn("/api/Products", ex.baseline)
            self.assertEqual(ex.baseline["/api/Products"]["status"], 200)

    def test_compose_hypothesis_fields(self):
        obs_a = {"endpoint": "/api/Addresss", "status": 200}
        obs_b = {"endpoint": "/api/BasketItems", "status": 200}
        h = compose_hypothesis(obs_a, obs_b)
        self.assertIn("compartilham", h["premissa_do_autor"])
        self.assertEqual(h["fonte"], "composicao")
        self.assertIn("GET", h["probe_minimo"])

    def test_detect_anomaly_status_drift(self):
        baseline = {"/api/X": {"status": 200, "bytes": 100}}
        label = detect_anomaly("/api/X", 500, 100, baseline)
        self.assertIsNotNone(label)
        self.assertIn("status drift", label)

    def test_detect_anomaly_no_drift(self):
        baseline = {"/api/X": {"status": 200, "bytes": 100}}
        label = detect_anomaly("/api/X", 200, 105, baseline)
        self.assertIsNone(label)

    def test_scoreboard_snapshot_handles_error(self):
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = Exception("network")
            snap = scoreboard_snapshot()
            self.assertIn("error", snap)

    def test_gate_verdict_not_proceed_skips_http(self):
        ex = AuthExecutor()
        ex.tokens["A"] = "tok"
        with patch.object(ex, "_http") as mock_http:
            action = {"route": "/api/X", "method": "GET", "identity": "A"}
            result = ex(action, {"verdict": "repeat_guard_disparado"})
            self.assertEqual(result["status"], 0)
            mock_http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
