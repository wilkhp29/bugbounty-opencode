#!/usr/bin/env python3
"""Test suite for bb_tool_guard.py and bb_browse_gate.py (offline, synthetic).

Run: python3 -m unittest discover -s scripts -p 'test_tool_guard.py'
No target traffic; all state goes to a temp dir.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from bb_tool_guard import (RepeatGuard, ScopeAllowlist, ScopeError,  # noqa: E402
                           expression_hash, log_dispatch, store_artifact,
                           store_blob, persist_state, synthetic_selftest)


class TestScopeAllowlist(unittest.TestCase):
    def test_default_is_localhost_3000(self):
        s = ScopeAllowlist()
        self.assertEqual(s.entries, ["localhost:3000"])
        self.assertEqual(s.check("http://localhost:3000/api/me"), "localhost:3000")

    def test_outsider_rejected(self):
        s = ScopeAllowlist(["localhost:3000"])
        for url in ("http://evil.example.com/x", "http://localhost:4000/",
                    "ftp://localhost:3000/"):
            with self.assertRaises(ScopeError, msg=url):
                s.check(url)
        # Same host:port but https is still in scope (port is what matters).
        self.assertEqual(s.check("https://localhost:3000/"), "localhost:3000")

    def test_host_only_entry_matches_any_port(self):
        s = ScopeAllowlist(["example.com"])
        self.assertEqual(s.check("http://example.com:8080/x"), "example.com:8080")
        self.assertEqual(s.check("https://example.com/x"), "example.com")
        with self.assertRaises(ScopeError):
            s.check("http://other.com/")

    def test_port_specific_entry_rejects_other_ports(self):
        s = ScopeAllowlist(["localhost:3000"])
        with self.assertRaises(ScopeError):
            s.check("http://localhost:4000/")

    def test_full_url_entry(self):
        s = ScopeAllowlist(["http://localhost:3000"])
        self.assertEqual(s.check("http://localhost:3000/"), "localhost:3000")

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            ScopeAllowlist([])


class TestRepeatGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "tool_guard.json"
        self.guard = RepeatGuard(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_same_expression_twice_is_repeat(self):
        a = self.guard.check_expression("t1", "fetch('/x')")
        b = self.guard.check_expression("t1", "fetch('/x')")
        self.assertFalse(a["repeat"])
        self.assertTrue(b["repeat"])
        self.assertEqual(b["count"], 2)

    def test_different_tab_same_expression_is_not_repeat(self):
        a = self.guard.check_expression("t1", "fetch('/x')")
        b = self.guard.check_expression("t2", "fetch('/x')")
        self.assertFalse(a["repeat"])
        self.assertFalse(b["repeat"])

    def test_state_change_rearms_expression(self):
        self.guard.check_expression("t1", "fetch('/x')")
        self.guard.check_expression("t1", "fetch('/x')")
        r = self.guard.state_changed("t1")
        self.assertEqual(r["state_reset_for_tab"], "t1")
        c = self.guard.check_expression("t1", "fetch('/x')")
        self.assertFalse(c["repeat"])

    def test_url_repeat(self):
        a = self.guard.check_url("http://localhost:3000/a")
        b = self.guard.check_url("http://localhost:3000/a")
        self.assertFalse(a["repeat"])
        self.assertTrue(b["repeat"])

    def test_disparados_count(self):
        self.guard.check_expression("t1", "e1")
        self.guard.check_expression("t1", "e1")  # disparado 1
        self.guard.check_url("http://x/a")
        self.guard.check_url("http://x/a")      # disparado 2
        self.assertEqual(self.guard.stats()["disparados"], 2)

    def test_persist_mode_0600_and_reload(self):
        self.guard.check_expression("t1", "e1")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        g2 = RepeatGuard(self.path)
        self.assertEqual(g2.stats()["expressions_tracked"], 1)

    def test_expression_hash_stable(self):
        self.assertEqual(expression_hash("t", "e"), expression_hash("t", "e"))
        self.assertNotEqual(expression_hash("t", "e"), expression_hash("t2", "e"))


class TestBlobStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_returns_ref_preview_size_sha(self):
        r = store_blob(self.sd, "x" * 5000, preview_chars=100)
        self.assertTrue(r["ref"].startswith("STATE/blobs/"))
        self.assertEqual(r["size"], 5000)
        self.assertLessEqual(len(r["preview"]), 100)
        self.assertEqual(len(r["sha256"]), 64)
        self.assertNotIn("x" * 5000, json.dumps(r))  # no full inline content

    def test_blob_file_mode_0600(self):
        r = store_blob(self.sd, "content")
        self.assertEqual(os.stat(r["blob_path"]).st_mode & 0o777, 0o600)

    def test_dedup_same_content(self):
        a = store_blob(self.sd, "same")
        b = store_blob(self.sd, "same")
        self.assertEqual(a["sha256"], b["sha256"])
        self.assertEqual(a["blob_path"], b["blob_path"])


class TestDownloadOnce(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_download_true_second_cached(self):
        a = store_artifact(self.sd, "main.js", "console.log(1)")
        b = store_artifact(self.sd, "main.js", "console.log(1)")
        self.assertTrue(a["downloaded"])
        self.assertFalse(b["downloaded"])
        self.assertEqual(a["sha256"], b["sha256"])

    def test_different_content_new_artifact(self):
        a = store_artifact(self.sd, "main.js", "v1")
        b = store_artifact(self.sd, "main.js", "v2")
        self.assertNotEqual(a["sha256"], b["sha256"])
        self.assertTrue(b["downloaded"])


class TestPersistState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_persist_returns_path_sha_mode(self):
        conf = persist_state(self.sd, "ids.json", {"lane": "AUTH"})
        self.assertTrue(conf["path"].endswith("ids.json"))
        self.assertEqual(len(conf["sha256"]), 64)
        self.assertEqual(conf["mode"], "0o600")
        self.assertTrue(conf["persisted"])

    def test_persist_roundtrip(self):
        obj = {"hypothesis_ids": ["h1", "h2"], "candidates": []}
        conf = persist_state(self.sd, "reservations/AUTH.json", obj)
        loaded = json.loads(Path(conf["path"]).read_text())
        self.assertEqual(loaded, obj)


class TestBrowseGateCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "bb_browse_gate.py"), *args],
            capture_output=True, text=True, input=stdin)

    def test_gate_proceed_exit0(self):
        r = self._run("gate", "--state-dir", self.sd, "--tab", "1",
                      "--kind", "navigate", "--url", "http://localhost:3000/a")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["verdict"], "proceed")

    def test_gate_repeat_exit10(self):
        for _ in range(2):
            r = self._run("gate", "--state-dir", self.sd, "--tab", "1",
                          "--kind", "navigate", "--url", "http://localhost:3000/a")
        self.assertEqual(r.returncode, 10)
        self.assertEqual(json.loads(r.stdout)["verdict"], "repeat_guard_disparado")

    def test_gate_out_of_scope_exit11(self):
        r = self._run("gate", "--state-dir", self.sd, "--tab", "1",
                      "--kind", "navigate", "--url", "http://evil.example.com/")
        self.assertEqual(r.returncode, 11)
        self.assertEqual(json.loads(r.stdout)["verdict"], "out_of_scope")

    def test_gate_custom_allowlist(self):
        r = self._run("gate", "--state-dir", self.sd, "--tab", "1",
                      "--kind", "navigate", "--url", "http://test.local:9000/",
                      "--allowlist", "test.local:9000")
        self.assertEqual(r.returncode, 0)

    def test_state_changed_rearms(self):
        self._run("gate", "--state-dir", self.sd, "--tab", "5",
                  "--kind", "navigate", "--url", "http://localhost:3000/b")
        self._run("gate", "--state-dir", self.sd, "--tab", "5",
                  "--kind", "navigate", "--url", "http://localhost:3000/b")
        r = self._run("state-changed", "--state-dir", self.sd, "--tab", "5")
        self.assertEqual(r.returncode, 0)
        r2 = self._run("gate", "--state-dir", self.sd, "--tab", "5",
                       "--kind", "navigate", "--url", "http://localhost:3000/b")
        self.assertEqual(r2.returncode, 0)  # proceed again after state change

    def test_store_blob_cli(self):
        r = self._run("store-blob", "--state-dir", self.sd,
                      "--preview", "50", stdin="y" * 300)
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertEqual(out["size"], 300)
        self.assertLessEqual(len(out["preview"]), 50)

    def test_store_artifact_cli(self):
        r = self._run("store-artifact", "--state-dir", self.sd,
                      "--name", "bundle.js", stdin="bundle-v1")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["downloaded"])
        self.assertEqual(out["size"], len("bundle-v1"))


class TestRequestLogIntegration(unittest.TestCase):
    """P1.a: the gate logs every proceeding dispatch to request_log.csv."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "bb_browse_gate.py"), *args],
            capture_output=True, text=True, input=stdin)

    def test_proceed_dispatch_is_logged(self):
        r = self._run("gate", "--state-dir", self.sd, "--tab", "t1",
                      "--kind", "eval", "--url", "http://localhost:3000/api/x",
                      "--expr", "fetch('/api/x')")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["request_log"]["logged"])
        csv_path = self.sd / "request_log.csv"
        self.assertTrue(csv_path.exists())
        content = csv_path.read_text()
        self.assertIn("deliberate", content)
        self.assertIn("EVAL", content)
        self.assertIn("/api/x", content)

    def test_repeat_dispatch_not_logged(self):
        # Two gates with same URL: second is a repeat and must NOT be logged.
        self._run("gate", "--state-dir", self.sd, "--tab", "t1",
                  "--kind", "navigate", "--url", "http://localhost:3000/a")
        r2 = self._run("gate", "--state-dir", self.sd, "--tab", "t1",
                       "--kind", "navigate", "--url", "http://localhost:3000/a")
        self.assertEqual(r2.returncode, 10)
        out = json.loads(r2.stdout)
        self.assertNotIn("request_log", out)

    def test_out_of_scope_dispatch_not_logged(self):
        r = self._run("gate", "--state-dir", self.sd, "--tab", "t1",
                      "--kind", "navigate", "--url", "http://evil.example.com/")
        self.assertEqual(r.returncode, 11)
        self.assertFalse((self.sd / "request_log.csv").exists())

    def test_log_dispatch_helper_direct(self):
        res = log_dispatch(self.sd, "GET", "/api/y", 200, kind="automatic",
                           note="browser-automatic")
        self.assertTrue(res["logged"])
        content = (self.sd / "request_log.csv").read_text()
        self.assertIn("automatic", content)

    def test_log_automatic_cli_strips_query_ids(self):
        r = self._run("log-automatic", "--state-dir", self.sd,
                      "--url", "http://localhost:3000/api/items?id=42&sort=asc",
                      "--method", "GET", "--status", "200",
                      "--note", "page-load")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["logged"])
        content = (self.sd / "request_log.csv").read_text()
        self.assertIn("automatic", content)
        self.assertIn("/api/items", content)
        # Query string must NOT leak into the route column.
        self.assertNotIn("id=42", content)
        self.assertNotIn("sort=asc", content)

    def test_log_automatic_cli_defaults(self):
        r = self._run("log-automatic", "--state-dir", self.sd,
                      "--url", "http://localhost:3000/assets/main.css")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["logged"])
        self.assertEqual(out["row"]["method"], "GET")
        self.assertEqual(out["row"]["status"], "200")


class TestSyntheticSelftest(unittest.TestCase):
    def test_all_ok(self):
        with tempfile.TemporaryDirectory() as td:
            report = synthetic_selftest(td)
            self.assertTrue(report["all_ok"], json.dumps(report, indent=2))


if __name__ == "__main__":
    unittest.main()
