#!/usr/bin/env python3
"""bb_browse_gate — tool-level gate every browse/HTTP dispatch must pass.

This is the harness wrapper for browse_eval / browse_network / browse_tabs and
direct HTTP dispatches. It is the enforcement point the Dany prompt cannot be:
scope (P0.5), repeat guard (P0.1), blob store (P0.2), download-once artifacts
(P0.3) and state persistence (P0.4) all live here, in code.

Usage (CLI, JSON in → JSON out, stdlib only):

  # Combined gate for a page load:
  python3 scripts/bb_browse_gate.py gate \
      --state-dir /abs/STATE --tab 1 \
      --url "http://localhost:3000/api/me" --kind navigate

  # Gate for a JS expression in a tab:
  python3 scripts/bb_browse_gate.py gate \
      --state-dir /abs/STATE --tab 1 \
      --url "http://localhost:3000" \
      --expr "fetch('/api/me').then(r=>r.json())" --kind eval

  # Record a state change so the repeat guard rearms for that tab:
  python3 scripts/bb_browse_gate.py state-changed \
      --state-dir /abs/STATE --tab 1

Exit codes: 0 = proceed, 10 = repeat_guard_disparado (caller should reuse
cached result or move to the next hypothesis), 11 = out_of_scope (caller must
not send the request), 2 = bad input.

Output is always a single JSON object:
  {"verdict": "proceed"|"repeat_guard_disparado"|"out_of_scope",
   "scope": {...}, "repeat": {...}, "blob": {...}|null,
   "artifact": {...}|null}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bb_tool_guard import (RepeatGuard, ScopeAllowlist, ScopeError,  # noqa: E402
                           log_dispatch, store_artifact, store_blob)

VERDICT_PROCEED = "proceed"
VERDICT_REPEAT = "repeat_guard_disparado"
VERDICT_SCOPE = "out_of_scope"


def run_gate(state_dir: str, tab: str, kind: str,
             url: str | None, expr: str | None,
             allowlist: ScopeAllowlist,
             log_request: bool = True) -> dict:
    out: dict = {"verdict": VERDICT_PROCEED, "tab": str(tab), "kind": kind}
    errors: list[str] = []

    # P0.5 scope enforcer — checked first, at tool level.
    if url:
        try:
            host = allowlist.check(url)
            out["scope"] = {"url": url, "allowed_host": host,
                            "allowlist": allowlist.entries}
        except ScopeError as exc:
            out["scope"] = {"url": url, "allowed_host": None,
                            "allowlist": allowlist.entries, "reason": str(exc)}
            out["verdict"] = VERDICT_SCOPE
            errors.append("out_of_scope")

    guard = RepeatGuard(Path(state_dir) / "tool_guard.json")

    # P0.1 repeat guard — expression hash per tab, plus URL hash.
    repeat: dict = {}
    if expr is not None:
        repeat["expression"] = guard.check_expression(tab, expr)
    if url is not None and kind in ("navigate", "eval", "fetch"):
        repeat["url"] = guard.check_url(url, tab=tab)
    if repeat:
        out["repeat"] = repeat
        if any(v.get("repeat") for v in repeat.values()):
            out["verdict"] = VERDICT_REPEAT
            errors.append("repeat_guard_disparado")

    # P1.a request log — only dispatches that pass the gate are logged.
    # Log when we have a URL, OR when it's an eval dispatch (expression only,
    # route defaults to "/" since the eval runs in the current page context).
    if log_request and out["verdict"] == VERDICT_PROCEED and (url is not None or expr is not None):
        method = "GET" if kind in ("navigate", "fetch") else "EVAL"
        route = urlsplit(url).path if url else "/"
        note = f"gate:{kind}:tab={tab}"
        if url is None and expr is not None:
            note += ":expr-only"
        log = log_dispatch(state_dir, method, route, 200,
                           kind="deliberate", note=note)
        out["request_log"] = {"logged": log.get("logged", False),
                              "path": log.get("path"),
                              "total": log.get("total")}

    # P0.2/P0.3 hooks: caller may pass large output via --body-stdin after the
    # gate; here we only expose the helpers so the wrapper contract is complete.
    out["blob_helper"] = "store_blob(state_dir, content) -> {ref, preview, size, sha256}"
    out["artifact_helper"] = "store_artifact(state_dir, name, content) -> {ref, size, sha256, downloaded}"
    out["errors"] = errors
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Dany browse/HTTP tool gate")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gate", help="gate one browse/HTTP dispatch")
    g.add_argument("--state-dir", required=True)
    g.add_argument("--tab", required=True)
    g.add_argument("--kind", default="navigate",
                   choices=["navigate", "eval", "fetch", "network"])
    g.add_argument("--url", default=None)
    g.add_argument("--expr", default=None)
    g.add_argument("--allowlist", default=None,
                   help="comma-separated host[:port] allowlist (default: BB_SCOPE_ALLOWLIST env or localhost:3000)")

    s = sub.add_parser("state-changed", help="record tab state change, rearming repeat guard")
    s.add_argument("--state-dir", required=True)
    s.add_argument("--tab", required=True)

    b = sub.add_parser("store-blob", help="store large output as blob (P0.2)")
    b.add_argument("--state-dir", required=True)
    b.add_argument("--preview", type=int, default=400)

    a = sub.add_parser("store-artifact", help="download-once artifact (P0.3)")
    a.add_argument("--state-dir", required=True)
    a.add_argument("--name", required=True)

    la = sub.add_parser("log-automatic",
                        help="log browser-automatic network entries (P1.a "
                             "automatic side of the ledger)")
    la.add_argument("--state-dir", required=True)
    la.add_argument("--url", required=True,
                    help="request URL; query/IDs are stripped to the route")
    la.add_argument("--method", default="GET")
    la.add_argument("--status", default="200")
    la.add_argument("--note", default="browser-automatic")

    args = ap.parse_args()

    if args.cmd == "gate":
        allowlist = (ScopeAllowlist([e.strip() for e in args.allowlist.split(",") if e.strip()])
                     if args.allowlist else ScopeAllowlist.from_env())
        if not args.url and args.expr is None:
            print(json.dumps({"verdict": "bad_input",
                              "reason": "gate needs at least --url or --expr"}))
            return 2
        result = run_gate(args.state_dir, args.tab, args.kind,
                          args.url, args.expr, allowlist)
        print(json.dumps(result, indent=2))
        if result["verdict"] == VERDICT_SCOPE:
            return 11
        if result["verdict"] == VERDICT_REPEAT:
            return 10
        return 0

    if args.cmd == "state-changed":
        guard = RepeatGuard(Path(args.state_dir) / "tool_guard.json")
        print(json.dumps(guard.state_changed(args.tab), indent=2))
        return 0

    if args.cmd == "store-blob":
        content = sys.stdin.read()
        print(json.dumps(store_blob(args.state_dir, content, args.preview), indent=2))
        return 0

    if args.cmd == "store-artifact":
        content = sys.stdin.read()
        print(json.dumps(store_artifact(args.state_dir, args.name, content), indent=2))
        return 0

    if args.cmd == "log-automatic":
        # Automatic side of the ledger: page-load traffic the browser made on
        # its own. Route is the URL path without query/IDs. kind=automatic.
        route = urlsplit(args.url).path or "/"
        res = log_dispatch(args.state_dir, args.method, route, args.status,
                           kind="automatic", note=args.note)
        print(json.dumps(res, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
