#!/usr/bin/env python3
"""Read the OWASP Juice Shop challenge catalog, hints and solved scoreboard.

This helper is intentionally read-only and restricted to loopback URLs. It
does not solve challenges or issue state-changing requests.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


def get_json(url):
    opener = urllib.request.build_opener(NoRedirect())
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with opener.open(req, timeout=8) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}: {url}")
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="Exact in-scope Juice Shop origin, e.g. http://127.0.0.1:3004")
    parser.add_argument("--hints", action="store_true", help="Include available challenge hints")
    args = parser.parse_args()
    parts = urllib.parse.urlsplit(args.target)
    if (parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"}
            or not parts.port or parts.username or parts.password or parts.path not in {"", "/"}
            or parts.query or parts.fragment):
        parser.error("--target must be a plain HTTP loopback origin with an explicit port")
    origin = f"http://{parts.netloc}"
    try:
        payload = get_json(origin + "/api/Challenges")
        challenges = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(challenges, list):
            raise RuntimeError("unexpected /api/Challenges response")
        enabled = [c for c in challenges if not c.get("disabledEnv")]
        solved = [c for c in enabled if c.get("solved") is True]
        print(f"score={len(solved)}/{len(enabled)} total={len(challenges)} disabled={len(challenges)-len(enabled)}")
        print("SOLVED")
        for c in solved:
            print(f"{c.get('id')}\t{c.get('key')}\t{c.get('category')}")
        print("PENDING")
        hints_url = origin + "/api/Hints?ChallengeId="
        for c in sorted((x for x in enabled if not x.get("solved")), key=lambda x: (x.get("difficulty", 99), x.get("id", 0))):
            deps = c.get("ChallengeDependencies") or []
            dep_text = ",".join(str(d.get("name") or d.get("key") or d.get("id")) for d in deps)
            print(f"{c.get('id')}\t{c.get('key')}\t{c.get('category')}\tdifficulty={c.get('difficulty')}\tdeps={dep_text}")
            if args.hints:
                # The local lab is still subject to the campaign's low-noise
                # request ceiling. Space hint lookups below 3 requests/sec.
                time.sleep(0.35)
                hints = get_json(hints_url + urllib.parse.quote(str(c.get("id"))))
                hint_rows = hints.get("data", []) if isinstance(hints, dict) else []
                for h in hint_rows:
                    text = " ".join(str(h.get("text", "")).split())
                    if text:
                        print(f"  hint[{h.get('order')}]: {text}")
        return 0
    except (OSError, ValueError, RuntimeError, urllib.error.URLError) as exc:
        print(f"scoreboard read failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
