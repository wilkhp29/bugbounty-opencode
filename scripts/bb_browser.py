#!/usr/bin/env python3
"""bb_browser — Run 12 browser oracle (Selenium + headless Chromium).

The browser oracle observes execution, not just DOM text:
  - injects an early script that records alert/confirm/prompt calls and sets a
    DOM marker, so dialog execution is attributable to the payload;
  - optionally receives an out-of-band local callback;
  - saves screenshot + DOM snapshot + event log to the artifacts directory;
  - renders a target in an iframe and compares with an X-Frame-Options DENY
    control page;
  - performs a real cross-origin browser request against a test-owned target.

All artifact files are written with mode 0600.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

CHROMIUM = "/usr/bin/chromium"
CHROMEDRIVER = "/usr/bin/chromedriver"

XSS_HOOK_JS = r"""
(function () {
  if (window.__run12_hooked) return;
  window.__run12_hooked = true;
  window.__run12_xss_events = [];
  function rec(kind, msg) {
    try {
      window.__run12_xss_events.push({kind: kind, msg: String(msg), ts: Date.now()});
      document.documentElement.setAttribute('data-run12-xss', String(msg));
    } catch (e) {}
  }
  window.alert = function (msg) { rec('dialog', msg); };
  window.confirm = function (msg) { rec('dialog', msg); return true; };
  window.prompt = function (msg, def) { rec('dialog', msg); return 'run12'; };
})();
"""


def _write_0600(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8") if isinstance(content, str) else content
    tmp = path.with_suffix(path.suffix + f".{uuid.uuid4().hex[:6]}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


class CallbackServer:
    """Tiny local HTTP server recording callback hits."""

    def __init__(self, host: str = "127.0.0.1"):
        self.host = host
        self.hits: list[dict] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> "CallbackServer":
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                outer.hits.append({"method": "GET", "path": self.path,
                                   "ts": time.time()})
                body = b"ok"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):  # noqa: N802
                outer.hits.append({"method": "POST", "path": self.path,
                                   "ts": time.time()})
                self.send_response(204)
                self.end_headers()

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer((self.host, 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        daemon=True)
        self._thread.start()
        return self

    @property
    def port(self) -> int:
        assert self._server is not None
        return self._server.server_address[1]

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


class StaticPageServer:
    """Local HTTP server serving configurable pages and recording hits."""

    def __init__(self, host: str = "localhost"):
        self.host = host
        self.pages: dict[str, tuple[int, str, dict]] = {}
        self.post_pages: dict[str, tuple[int, str, dict]] = {}
        self.hits: list[dict] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def set_page(self, path: str, body: str, headers: dict | None = None,
                 status: int = 200) -> None:
        self.pages[path] = (status, body, headers or {})

    def set_post_page(self, path: str, body: str, headers: dict | None = None,
                      status: int = 200) -> None:
        self.post_pages[path] = (status, body, headers or {})

    def start(self) -> "StaticPageServer":
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self, mapping):
                if self.command == "POST":
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(min(length, 65536)).decode(
                        "utf-8", errors="replace") if length else ""
                    outer.hits.append({"method": "POST", "path": self.path,
                                       "body": raw[:2000],
                                       "content_type": self.headers.get(
                                           "Content-Type"),
                                       "origin": self.headers.get("Origin")})
                else:
                    outer.hits.append({"method": self.command,
                                       "path": self.path})
                status, body, headers = mapping.get(
                    self.path, (404, "not found", {}))
                encoded = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(encoded)

            def do_GET(self):  # noqa: N802
                self._serve(outer.pages)

            def do_POST(self):  # noqa: N802
                self._serve(outer.post_pages)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer((self.host, 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        daemon=True)
        self._thread.start()
        return self

    @property
    def origin(self) -> str:
        assert self._server is not None
        return f"http://{self.host}:{self._server.server_address[1]}"

    def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


class _FrameBlocked(Exception):
    pass


class BrowserOracle:
    """Headless Chromium oracle. Fails closed if the driver is unavailable."""

    def __init__(self, base_url: str = "http://localhost:3000",
                 artifacts_dir: str | Path = "STATE/evidence/artifacts",
                 timeout: int = 15):
        self.base_url = base_url.rstrip("/")
        self.artifacts_dir = Path(artifacts_dir)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.artifacts_dir, 0o700)
        self.timeout = timeout
        self.driver = None

    # ---- driver lifecycle ----
    def _ensure_driver(self):
        if self.driver is not None:
            return self.driver
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service

        opts = Options()
        opts.binary_location = CHROMIUM
        opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1280,1000")
        opts.add_argument("--no-first-run")
        opts.add_argument("--disable-background-networking")
        service = Service(CHROMEDRIVER)
        self.driver = webdriver.Chrome(service=service, options=opts)
        self.driver.set_page_load_timeout(self.timeout)
        self.driver.set_script_timeout(self.timeout)
        return self.driver

    def close(self) -> None:
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None

    def reset(self) -> None:
        if self.driver is None:
            return
        try:
            self.driver.delete_all_cookies()
            self.driver.get(self.base_url)
            self.driver.execute_script(
                "try{localStorage.clear();sessionStorage.clear();}catch(e){}")
        except Exception:
            pass

    def install_xss_hook(self) -> None:
        d = self._ensure_driver()
        try:
            d.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument",
                              {"source": XSS_HOOK_JS})
        except Exception:
            pass

    def set_auth(self, token: str, basket_id: int | str | None = None) -> None:
        """Set both Juice Shop auth transports for SPA + API requests."""
        d = self._ensure_driver()
        d.get(self.base_url)
        d.add_cookie({"name": "token", "value": token, "path": "/",
                      "domain": urlsplit(self.base_url).hostname or "localhost"})
        js = "localStorage.setItem('token', arguments[0]);"
        args = [token]
        if basket_id is not None:
            js += "sessionStorage.setItem('bid', String(arguments[1]));"
            args.append(str(basket_id))
        d.execute_script(js, *args)

    # ---- artifact helpers ----
    def _artifacts(self, prefix: str, driver) -> dict:
        safe = "".join(c if c.isalnum() or c in "-_." else "-" for c in prefix)
        stem = f"{safe}-{uuid.uuid4().hex[:6]}"
        shot = self.artifacts_dir / f"{stem}.png"
        dom_path = self.artifacts_dir / f"{stem}.html"
        try:
            shot.write_bytes(driver.get_screenshot_as_png())
            os.chmod(shot, 0o600)
        except Exception:
            shot = self.artifacts_dir / f"{stem}.png.missing"
            _write_0600(shot, "")
        try:
            _write_0600(dom_path, driver.page_source)
        except Exception:
            _write_0600(dom_path, "")
        return {"screenshot_path": str(shot), "dom_path": str(dom_path),
                "artifact_stem": stem}

    # ---- XSS execution oracle ----
    def xss_observe(self, url: str, payload_marker: str, prefix: str,
                    callback_server: CallbackServer | None = None,
                    auth: tuple[str, int | str | None] | None = None,
                    wait_s: float = 2.0) -> dict:
        """Navigate URL and observe actual payload execution.

        Positive only when a dialog was captured, a local callback arrived, or
        the injected DOM marker exists. Raw text in DOM without execution is
        not confirmation.
        """
        result = {
            "available": False, "url": url, "execution": {"dialog": [],
                                                          "callback": [],
                                                          "dom_marker": False},
            "screenshot_path": None, "dom_path": None, "log_path": None,
            "title": "", "body_excerpt": "", "error": None,
        }
        try:
            d = self._ensure_driver()
            result["available"] = True
            self.install_xss_hook()
            d = self._ensure_driver()
            d.delete_all_cookies()
            try:
                d.get(self.base_url)
                d.execute_script(
                    "try{localStorage.clear();sessionStorage.clear();}catch(e){}")
            except Exception:
                pass
            if auth:
                self.set_auth(auth[0], auth[1] if len(auth) > 1 else None)
            if callback_server is not None:
                callback_server.hits.clear()
            d.get(url)
            time.sleep(wait_s)
            events = d.execute_script(
                "return window.__run12_xss_events || [];") or []
            dialogs = [e.get("msg", "") for e in events
                       if isinstance(e, dict) and e.get("kind") == "dialog"]
            dom_marker = False
            try:
                dom_marker = bool(d.execute_script(
                    "return document.documentElement.getAttribute('data-run12-xss');"))
            except Exception:
                pass
            callbacks = []
            if callback_server is not None:
                callbacks = [h.get("path") for h in callback_server.hits
                             if payload_marker and payload_marker in h.get("path", "")
                             or payload_marker in h.get("path", "")]
            result["execution"] = {"dialog": dialogs, "callback": callbacks,
                                   "dom_marker": dom_marker}
            result["title"] = d.title
            try:
                text = d.find_element("tag name", "body").text
                result["body_excerpt"] = text[:800]
            except Exception:
                pass
            arts = self._artifacts(prefix, d)
            result.update(arts)
            try:
                result["payload_marker_in_dom"] = bool(d.execute_script(
                    "var m=arguments[0];"
                    "return Array.prototype.some.call("
                    "document.querySelectorAll('script,img,iframe,svg,object,embed,link,style'),"
                    "function(e){return (e.outerHTML||'').indexOf(m)>=0;});",
                    payload_marker))
            except Exception:
                result["payload_marker_in_dom"] = False
            log_path = self.artifacts_dir / f"{arts['artifact_stem']}.json"
            _write_0600(log_path, json.dumps({
                "url": url, "payload_marker": payload_marker,
                "execution": result["execution"],
                "payload_marker_in_dom": result["payload_marker_in_dom"],
                "title": result["title"], "ts": time.time(),
            }, indent=2))
            result["log_path"] = str(log_path)
        except Exception as exc:
            result["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            if result["available"]:
                try:
                    arts = self._artifacts(prefix, self._ensure_driver())
                    result.update(arts)
                except Exception:
                    pass
        return result

    # ---- clickjacking / framing oracle ----
    def clickjacking_observe(self, target_url: str, prefix: str,
                             deny_control_url: str | None = None,
                             wait_s: float = 3.0) -> dict:
        """Render target in a cross-origin iframe and verify interaction.

        Positive evidence requires: real headers missing framing protection,
        the frame renders, a sensitive/interactive control is visible, and a
        non-destructive interaction (typing into the form field) succeeds.
        Negative control embeds a local page that returns X-Frame-Options DENY.
        """
        out = {
            "available": False, "framed": False,
            "interactive_sensitive_action": False,
            "headers": {}, "headers_missing": False,
            "control_blocked": False, "screenshot_path": None,
            "dom_path": None, "log_path": None, "error": None,
            "target_url": target_url, "frame_url": None,
        }
        server = StaticPageServer(host="localhost")
        try:
            # Header inspection (follow redirects, keep final headers).
            req = urllib.request.Request(target_url, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    out["target_status"] = resp.status
            except urllib.error.HTTPError as exc:
                headers = {k.lower(): v for k, v in exc.headers.items()}
                out["target_status"] = exc.code
            out["headers"] = {k: headers.get(k) for k in
                              ("x-frame-options", "content-security-policy")}
            out["headers_missing"] = (
                not headers.get("x-frame-options")
                and "frame-ancestors" not in (headers.get(
                    "content-security-policy", "").lower()))
            # Local deny-target page: the TARGET of the iframe sends DENY.
            deny_target_body = (
                "<!doctype html><html><body><h1>deny-control</h1>"
                "<form><input type='email' id='email'>"
                "<button id='submit' type='button'>Deny Control</button>"
                "</form></body></html>")
            server.set_page("/deny-target", deny_target_body,
                            headers={"X-Frame-Options": "DENY"})
            server.start()
            frame_html = (
                "<!doctype html><html><body><h1>frame-host</h1>"
                f"<iframe id='target' src='{target_url}' "
                "style='width:1000px;height:800px;border:1px solid #000'>"
                "</iframe></body></html>")
            deny_wrapper = (
                "<!doctype html><html><body><h1>deny-wrapper</h1>"
                f"<iframe id='deny' src='{server.origin}/deny-target' "
                "style='width:1000px;height:800px;border:1px solid #000'>"
                "</iframe></body></html>")
            server.set_page("/frame", frame_html)
            server.set_page("/deny-frame", deny_wrapper)
            deny_url = deny_control_url or f"{server.origin}/deny-frame"

            d = self._ensure_driver()
            out["available"] = True
            d.delete_all_cookies()
            d.get(f"{server.origin}/frame")
            # Wait for the framed SPA to render the sensitive form.
            deadline = time.time() + max(2.0, wait_s * 2)
            frame_dom = ""
            while True:
                try:
                    frames = d.find_elements("tag name", "iframe")
                    if frames:
                        d.switch_to.frame(frames[0])
                        out["frame_url"] = d.execute_script(
                            "return window.location.href")
                        has_pw = bool(d.execute_script(
                            "var e=document.querySelector('input[type=password]');"
                            "return !!(e && e.offsetParent !== null && "
                            "!e.disabled && !e.readOnly);"))
                        has_submit = bool(d.execute_script(
                            "var b=document.querySelector('button,input[type=submit]');"
                            "return !!(b && b.offsetParent !== null && !b.disabled);"))
                        if has_pw and has_submit:
                            break
                        d.switch_to.default_content()
                    if time.time() >= deadline:
                        break
                    time.sleep(0.25)
                except Exception:
                    try:
                        d.switch_to.default_content()
                    except Exception:
                        pass
                    if time.time() >= deadline:
                        break
                    time.sleep(0.25)
            try:
                d.switch_to.default_content()
            except Exception:
                pass
            try:
                frames = d.find_elements("tag name", "iframe")
                if frames:
                    try:
                        d.switch_to.frame(frames[0])
                    except Exception:
                        pass
                    out["frame_url"] = d.execute_script(
                        "return window.location.href")
                    body_text = d.execute_script(
                        "return (document.body && document.body.innerText) || '';")
                    frame_blocked = (
                        str(out["frame_url"] or "").startswith("chrome-error://")
                        or "refused to connect" in body_text.lower()
                        or "blocked by" in body_text.lower()
                        or "frame-ancestors" in body_text.lower())
                    out["frame_error_page"] = frame_blocked
                    if frame_blocked:
                        has_pw = has_submit = False
                        clickable = False
                        interaction = {"attempted": False, "typed": None,
                                       "value_after": None, "selector": None}
                        frame_dom = ""
                        out["interaction"] = interaction
                        out["interactive_sensitive_action"] = False
                        out["frame_interactive_controls"] = False
                        out["frame_body_excerpt"] = str(body_text)[:300]
                        out["framed"] = False
                        d.switch_to.default_content()
                        raise _FrameBlocked()
                    has_pw = bool(d.execute_script(
                        "var e=document.querySelector('input[type=password]');"
                        "return !!(e && e.offsetParent !== null && "
                        "!e.disabled && !e.readOnly);"))
                    has_submit = bool(d.execute_script(
                        "var b=document.querySelector('button,input[type=submit]');"
                        "return !!(b && b.offsetParent !== null && !b.disabled);"))
                    clickable = bool(d.execute_script(
                        "return document.querySelectorAll('button,input,a').length > 0;"))
                    # Non-destructive interaction: type a canary into visible email
                    interaction = {"attempted": False, "typed": None,
                                   "value_after": None, "selector": None}
                    try:
                        from selenium.webdriver.common.by import By
                        cands = d.find_elements(By.CSS_SELECTOR,
                            "input[type=email], input[type=text], input[name=email]")
                        typed = "run12-canary@example.invalid"
                        for el in cands:
                            try:
                                if el.is_displayed() and el.is_enabled():
                                    el.clear()
                                    el.send_keys(typed)
                                    interaction = {
                                        "attempted": True, "typed": typed,
                                        "value_after": el.get_attribute("value"),
                                        "selector": el.get_attribute(
                                            "id") or el.get_attribute("name")}
                                    break
                            except Exception:
                                continue
                    except Exception as exc:
                        interaction["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
                    frame_dom = d.execute_script(
                        "return document.documentElement.outerHTML") or ""
                    out["interaction"] = interaction
                    out["interactive_sensitive_action"] = bool(
                        has_pw and has_submit
                        and interaction.get("value_after") == interaction.get("typed"))
                    out["frame_interactive_controls"] = clickable
                    out["frame_body_excerpt"] = str(body_text)[:300]
                    out["framed"] = bool(has_pw or clickable or body_text.strip())
                    d.switch_to.default_content()
            except _FrameBlocked:
                try:
                    d.switch_to.default_content()
                except Exception:
                    pass
            except Exception as exc:
                out["frame_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
                try:
                    d.switch_to.default_content()
                except Exception:
                    pass
            arts = self._artifacts(prefix, d)
            out.update(arts)
            if frame_dom:
                frame_dom_path = self.artifacts_dir / f"{arts['artifact_stem']}.frame.html"
                _write_0600(frame_dom_path, frame_dom)
                out["frame_dom_path"] = str(frame_dom_path)
            # Negative control: a target returning X-Frame-Options DENY must
            # not render its body into the iframe.
            try:
                d.get(deny_url)
                time.sleep(0.75)
                blocked = False
                frames = d.find_elements("tag name", "iframe")
                if frames:
                    try:
                        d.switch_to.frame(frames[0])
                        ctrl_url = d.execute_script(
                            "return window.location.href") or ""
                        body = d.execute_script(
                            "return (document.body && document.body.innerText) || '';")
                        low = body.lower()
                        blocked = (
                            str(ctrl_url).startswith("chrome-error://")
                            or "refused to connect" in low
                            or "blocked" in low
                            or not body.strip())
                    except Exception:
                        blocked = True
                    finally:
                        try:
                            d.switch_to.default_content()
                        except Exception:
                            pass
                out["control_blocked"] = blocked
            except Exception:
                out["control_blocked"] = False
            log_path = self.artifacts_dir / f"{arts['artifact_stem']}.json"
            _write_0600(log_path, json.dumps(out, indent=2))
            out["log_path"] = str(log_path)
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        finally:
            try:
                server.close()
            except Exception:
                pass
        return out

    # ---- cross-origin browser CSRF helper ----
    def cross_origin_fetch(self, target_url: str, method: str, body: dict,
                           prefix: str, auth_token: str | None = None,
                           content_type: str = "application/json",
                           form_mode: bool = False,
                           extra_headers: dict | None = None,
                           wait_s: float = 2.0,
                           auth_cookie: bool = False) -> dict:
        """Serve a page on a different port and issue a browser request.

        ``form_mode=False`` uses fetch(credentials='include'); when JSON
        preflight is blocked the result is recorded (no state change -> not a
        confirmed CSRF). ``form_mode=True`` submits a real <form>, which is a
        simple cross-origin request.
        """
        out = {"available": False, "request_sent": False, "page_error": None,
               "fetch_status": None, "fetch_error": None,
               "origin": None, "attempted_url": target_url,
               "method": method.upper(), "screenshot_path": None,
               "dom_path": None, "log_path": None, "hits": []}
        server = StaticPageServer(host="localhost")
        try:
            if form_mode:
                fields = "".join(
                    f"<input name='{k}' value='{str(v)}'>" for k, v in body.items())
                page = (
                    "<!doctype html><html><body><form id='f' method='POST' "
                    f"action='{target_url}'>" + fields +
                    "<input type='submit'></form>"
                    "<script>document.getElementById('f').submit();</script>"
                    "</body></html>")
            else:
                headers = {"Content-Type": content_type}
                if extra_headers:
                    headers.update(extra_headers)
                page = (
                    "<!doctype html><html><body><h1>csrf-probe</h1>"
                    "<script>"
                    "window.__run12_csrf={sent:false,status:null,error:null};"
                    "fetch(" + json.dumps(target_url) + ",{method:" +
                    json.dumps(method.upper()) + ",credentials:'include',"
                    "headers:" + json.dumps(headers) + ",body:" +
                    json.dumps(json.dumps(body)) + "})"
                    ".then(function(r){window.__run12_csrf.sent=true;"
                    "window.__run12_csrf.status=r.status;})"
                    ".catch(function(e){window.__run12_csrf.sent=true;"
                    "window.__run12_csrf.error=String(e);});"
                    "</script></body></html>")
            server.set_page("/csrf", page)
            server.start()
            out["origin"] = server.origin
            d = self._ensure_driver()
            out["available"] = True
            d.delete_all_cookies()
            if auth_token:
                d.get(self.base_url)
                if auth_cookie:
                    d.add_cookie({"name": "token", "value": auth_token,
                                  "path": "/", "domain": "localhost"})
                d.execute_script("localStorage.setItem('token', arguments[0]);",
                                 auth_token)
            d.get(f"{server.origin}/csrf")
            time.sleep(wait_s)
            if not form_mode:
                state = d.execute_script("return window.__run12_csrf || {};")
                out["request_sent"] = bool(state.get("sent"))
                out["fetch_status"] = state.get("status")
                out["fetch_error"] = state.get("error")
            else:
                out["request_sent"] = True
            out["hits"] = list(server.hits)
            arts = self._artifacts(prefix, d)
            out.update(arts)
            log_path = self.artifacts_dir / f"{arts['artifact_stem']}.json"
            _write_0600(log_path, json.dumps(out, indent=2))
            out["log_path"] = str(log_path)
        except Exception as exc:
            out["page_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        finally:
            try:
                server.close()
            except Exception:
                pass
        return out
