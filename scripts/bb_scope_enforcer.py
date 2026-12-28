#!/usr/bin/env python3
"""bb_scope_enforcer — allowlist enforcement from SCOPE.md (Run 2, FASE 1a).

Parses STATE/SCOPE.md (TARGETS section) into an allowlist of hosts and
checks URLs against it. Wraps the lower-level ScopeAllowlist in
bb_tool_guard with a SCOPE.md-aware loader.

Exit codes: 0 in scope, 2 out of scope (CLI), 1 usage error.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parent))
from bb_tool_guard import ScopeAllowlist, ScopeError  # noqa: E402

# TARGETS section: lines starting with "- http..." or bare URLs.
_TARGET_LINE = re.compile(r"^\s*[-*]?\s*(https?://\S+)\s*$", re.MULTILINE)


def load_targets(scope_md: str | Path) -> list[str]:
    """Extract target URLs from SCOPE.md TARGETS section."""
    text = Path(scope_md).read_text(encoding="utf-8")
    urls = _TARGET_LINE.findall(text)
    if not urls:
        raise ValueError(f"no targets found in {scope_md}")
    return urls


def allowlist_from_scope(scope_md: str | Path) -> ScopeAllowlist:
    """Build a ScopeAllowlist from SCOPE.md targets."""
    urls = load_targets(scope_md)
    hosts = {urlsplit(u).netloc.lower() for u in urls}
    return ScopeAllowlist(entries=sorted(hosts))


def check_url(scope_md: str | Path, url: str) -> dict:
    """Check one URL against the SCOPE.md allowlist.

    Returns {in_scope: bool, url, host, reason?}.
    """
    al = allowlist_from_scope(scope_md)
    try:
        host = al.check(url)  # returns the matched host
        return {"in_scope": True, "url": url, "host": host}
    except ScopeError as exc:
        return {"in_scope": False, "url": url,
                "reason": str(exc)}


def main() -> int:
    ap = argparse.ArgumentParser(description="SCOPE.md allowlist enforcement")
    ap.add_argument("--scope-md", required=True, help="path to SCOPE.md")
    ap.add_argument("--url", help="single URL to check")
    args = ap.parse_args()

    try:
        al = allowlist_from_scope(args.scope_md)
    except (ValueError, OSError) as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return 1

    if args.url:
        result = check_url(args.scope_md, args.url)
        print(result)
        return 0 if result["in_scope"] else 2

    # No URL: just print the allowlist.
    print({"allowed_hosts": sorted(al._allowed_hosts())})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
