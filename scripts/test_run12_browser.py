#!/usr/bin/env python3
"""test_run12_browser.py — Run 12 browser-oracle tests (real headless Chromium).

Positive/negative execution oracles, actual HTTP framing header checks,
iframe interaction evidence, cross-origin CSRF form submission and artifact
preservation. Requires /usr/bin/chromium + /usr/bin/chromedriver.
"""
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_browser import BrowserOracle, CallbackServer, StaticPageServer


class BrowserOracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.artifacts = Path(cls.tmp.name) / "artifacts"
        cls.oracle = BrowserOracle("http://localhost:3000",
                                   artifacts_dir=cls.artifacts, timeout=15)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.oracle.close()
        except Exception:
            pass
        cls.tmp.cleanup()

    def _page_server(self, body, headers=None):
        srv = StaticPageServer(host="localhost")
        srv.set_page("/", body, headers=headers, status=200)
        srv.start()
        return srv

    def test_01_xss_dialog_execution_positive(self):
        srv = self._page_server(
            "<!doctype html><html><body><script>alert('run12-xss-pos')</script>"
            "</body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-xss-pos", "xss-pos", wait_s=1.0)
            self.assertTrue(res["available"], res)
            self.assertIn("run12-xss-pos", res["execution"]["dialog"])
            self.assertTrue(res["execution"]["dom_marker"])
        finally:
            srv.close()

    def test_02_xss_encoded_negative_no_execution(self):
        srv = self._page_server(
            "<!doctype html><html><body>&lt;script&gt;"
            "alert('run12-xss-neg')&lt;/script&gt;</body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-xss-neg", "xss-neg", wait_s=1.0)
            self.assertEqual(res["execution"]["dialog"], [])
            self.assertFalse(res["execution"]["dom_marker"])
            self.assertFalse(res["payload_marker_in_dom"])
        finally:
            srv.close()

    def test_03_xss_event_handler_execution_positive(self):
        srv = self._page_server(
            "<!doctype html><html><body><img src=x "
            "onerror=\"alert('run12-xss-img')\"></body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-xss-img", "xss-img", wait_s=1.0)
            self.assertIn("run12-xss-img", res["execution"]["dialog"])
        finally:
            srv.close()

    def test_04_xss_callback_positive(self):
        cb = CallbackServer().start()
        srv = self._page_server(
            "<!doctype html><html><body><script>"
            f"fetch('{cb.url}/run12-oob-callback')"
            "</script></body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-oob-callback", "xss-cb",
                callback_server=cb, wait_s=1.5)
            self.assertTrue(any("run12-oob-callback" in c
                                for c in res["execution"]["callback"]), res)
        finally:
            srv.close()
            cb.close()

    def test_05_xss_callback_negative_no_hit(self):
        cb = CallbackServer().start()
        srv = self._page_server(
            "<!doctype html><html><body>plain page, no callback</body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-no-callback", "xss-cb-neg",
                callback_server=cb, wait_s=1.0)
            self.assertEqual(res["execution"]["callback"], [])
            self.assertEqual(cb.hits, [])
        finally:
            srv.close()
            cb.close()

    def test_06_xss_artifacts_preserved_0600(self):
        srv = self._page_server(
            "<!doctype html><html><body><script>alert('run12-artifact')</script>"
            "</body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-artifact", "xss-art", wait_s=1.0)
            for key in ("screenshot_path", "dom_path", "log_path"):
                p = Path(res[key])
                self.assertTrue(p.is_file(), (key, p))
                self.assertGreater(p.stat().st_size, 0)
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
                self.assertTrue(str(p).startswith(str(self.artifacts)))
        finally:
            srv.close()

    def test_07_clickjacking_frame_interaction_positive(self):
        srv = self._page_server(
            "<!doctype html><html><body><h1>login</h1>"
            "<form><input type='email' id='email' name='email'>"
            "<input type='password' id='password' name='password'>"
            "<button id='submit' type='button'>Sign in</button>"
            "</form></body></html>")
        try:
            res = self.oracle.clickjacking_observe(
                srv.origin + "/", "click-pos", wait_s=1.5)
            self.assertTrue(res["headers_missing"], res)
            self.assertTrue(res["framed"], res)
            self.assertTrue(res["interactive_sensitive_action"], res)
            self.assertTrue(res["interaction"]["attempted"], res)
            self.assertEqual(res["interaction"]["value_after"],
                             "run12-canary@example.invalid")
            self.assertTrue(res["control_blocked"], res)
            self.assertTrue(Path(res["frame_dom_path"]).is_file())
        finally:
            srv.close()

    def test_08_clickjacking_deny_control_blocks_frame(self):
        srv = self._page_server(
            "<!doctype html><html><body><h1>login</h1>"
            "<form><input type='password' name='password'>"
            "<button type='button'>Sign in</button></form></body></html>")
        try:
            res = self.oracle.clickjacking_observe(
                srv.origin + "/", "click-deny", wait_s=1.0)
            self.assertTrue(res["control_blocked"], res)
        finally:
            srv.close()

    def test_09_clickjacking_real_response_header_blocks(self):
        srv = self._page_server(
            "<!doctype html><html><body><h1>protected</h1>"
            "<input type='password'><button>Enter</button></body></html>",
            headers={"X-Frame-Options": "DENY"})
        try:
            res = self.oracle.clickjacking_observe(
                srv.origin + "/", "click-hdr", wait_s=1.0)
            self.assertFalse(res["headers_missing"], res)
            self.assertEqual(res["headers"]["x-frame-options"], "DENY")
            self.assertFalse(res["framed"], res)
        finally:
            srv.close()

    def test_10_cross_origin_form_csrf_reaches_target(self):
        target = StaticPageServer(host="localhost")
        target.set_post_page("/profile", "<html><body>updated</body></html>")
        target.start()
        try:
            res = self.oracle.cross_origin_fetch(
                f"{target.origin}/profile", "POST",
                {"username": "run12-csrf-form"}, "csrf-pos",
                auth_token=None, form_mode=True, wait_s=1.5)
            self.assertTrue(res["available"], res)
            self.assertTrue(res["request_sent"])
            posts = [h for h in target.hits if h.get("method") == "POST"]
            self.assertEqual(len(posts), 1, target.hits)
            self.assertEqual(posts[0]["path"], "/profile")
            self.assertIn("username=run12-csrf-form", posts[0]["body"])
            self.assertNotEqual(res["origin"], target.origin)
        finally:
            target.close()

    def test_11_cross_origin_json_fetch_without_cors_negative(self):
        target = StaticPageServer(host="localhost")
        target.set_post_page("/api/update", "<html>should-not-matter</html>")
        target.start()
        try:
            res = self.oracle.cross_origin_fetch(
                f"{target.origin}/api/update", "POST",
                {"username": "run12-cors-block"}, "csrf-neg",
                auth_token=None, form_mode=False, wait_s=1.5)
            self.assertTrue(res["available"], res)
            # Browser preflight/fetch is blocked without CORS; either no
            # request reached the target or the browser recorded a fetch error.
            posts = [h for h in target.hits if h.get("method") == "POST"]
            self.assertTrue(res["fetch_error"] is not None or not posts, res)
        finally:
            target.close()

    def test_12_browser_oracle_artifacts_all_0600_under_artifacts_dir(self):
        srv = self._page_server(
            "<!doctype html><html><body><script>alert('run12-perm')</script>"
            "</body></html>")
        try:
            res = self.oracle.xss_observe(
                srv.origin + "/", "run12-perm", "xss-perm", wait_s=1.0)
            for p in self.artifacts.iterdir():
                if p.is_file():
                    self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600,
                                     str(p))
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main()
