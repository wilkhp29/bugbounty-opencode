#!/usr/bin/env python3
"""Dany tool guard — scope enforcer, repeat guard and blob store for browse/HTTP tools.

This module is the enforcement layer the Dany prompt alone cannot guarantee.
It is importable (library) and runnable (CLI) with stdlib only. It covers four
P0 harness gaps:

  P0.1  repeat_guard: same (tab, expression) hash or same URL twice without a
        state change is a repeat; the second call returns a cached verdict
        instead of letting the caller fire an identical request again.
  P0.2  blob_store: large tool output is written to STATE/blobs/<sha256> and
        the tool result becomes {ref, preview, size, sha256} — never a big
        inline blob.
  P0.5  scope_enforcer: an allowlist (host[:port]) is checked at tool level,
        not in the prompt. Requests outside the allowlist are refused.

P0.3 (download-once) and P0.4 (STATE persistence with chmod 600 + {path,
sha256}) are provided as helper functions so campaign code can use them.

P1.a  request_log integration: every gated dispatch appends a row to
      STATE/request_log.csv via RequestLogger (deliberate vs automatic),
      so request counts are never estimated.

State layout under a campaign STATE dir:
    STATE/tool_guard.json    repeat-guard + scope audit log (mode 0600)
    STATE/request_log.csv    per-dispatch request log (mode 0600)
    STATE/blobs/<sha256>     blob store content (mode 0600)
    STATE/artifacts/         download-once artifacts (mode 0600 files)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

try:
    from request_logger import RequestLogger
except ImportError:  # allow standalone use without the sibling module
    RequestLogger = None

# ---------------------------------------------------------------- P0.5 scope

class ScopeError(ValueError):
    """Raised when a URL is outside the tool-level allowlist."""


@dataclass
class ScopeAllowlist:
    """Tool-level host[:port] allowlist. Default: localhost:3000 only."""

    entries: list[str] = field(default_factory=lambda: ["localhost:3000"])

    def __post_init__(self) -> None:
        if not self.entries:
            raise ValueError("allowlist must not be empty")

    @classmethod
    def from_env(cls, var: str = "BB_SCOPE_ALLOWLIST") -> "ScopeAllowlist":
        raw = os.environ.get(var, "")
        entries = [e.strip() for e in raw.split(",") if e.strip()] or ["localhost:3000"]
        return cls(entries)

    def _allowed_hosts(self) -> set[str]:
        out = set()
        for e in self.entries:
            # Accept bare hosts, host:port, or full URLs.
            if "://" in e:
                parts = urlsplit(e)
                host = parts.hostname or ""
                port = parts.port
            else:
                host, _, port = e.partition(":")
            host = host.lower().strip()
            if not host:
                raise ValueError(f"bad allowlist entry: {e!r}")
            out.add(f"{host}:{port}" if port else host)
        return out

    def check(self, url: str) -> str:
        """Return the canonical host[:port] if allowed, else raise ScopeError.

        Matching rule: an allowlist entry WITH a port matches only that exact
        host:port. An entry WITHOUT a port matches any port on that host.
        """
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            raise ScopeError(f"unsupported scheme in {url!r}")
        host = (parts.hostname or "").lower()
        if not host:
            raise ScopeError(f"no host in {url!r}")
        canonical = f"{host}:{parts.port}" if parts.port else host
        allowed = self._allowed_hosts()
        # Exact host:port match (entry had a port, or URL has default-ish port).
        if canonical in allowed:
            return canonical
        # Host-only entry: entry is bare host, matches any port on that host.
        for entry in allowed:
            entry_host, _, entry_port = entry.partition(":")
            if entry_host == host and not entry_port:
                return canonical
        raise ScopeError(
            f"{url!r} outside allowlist {sorted(self.entries)} (got {canonical!r})"
        )


# ------------------------------------------------------------ P0.1 repeat guard

def expression_hash(tab: str | int, expression: str) -> str:
    """Stable hash of (tab, expression) for the repeat guard."""
    payload = json.dumps({"tab": str(tab), "expression": expression}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


@dataclass
class RepeatGuard:
    """Tracks dispatched (tab, expression) hashes and URL hashes.

    ``state_changed(tab)`` must be called by the wrapper whenever the caller
    reports that the tab state changed (navigation, DOM mutation, form submit).
    Without that signal, an identical hash seen twice is a repeat.
    """

    path: Path

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data: dict = {"expressions": {}, "urls": {}, "disparados": 0}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                # Corrupt guard log must not silently reset history.
                self.data = {"expressions": {}, "urls": {}, "disparados": 0,
                             "error": "guard_log_unparsable_reset"}
        for key in ("expressions", "urls"):
            self.data.setdefault(key, {})
        self.data.setdefault("disparados", 0)

    def _persist(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        os.chmod(self.path, 0o600)

    def check_expression(self, tab: str | int, expression: str) -> dict:
        """Return {repeat: bool, key, first_seen, last_seen}."""
        key = expression_hash(tab, expression)
        rec = self.data["expressions"].get(key)
        now = time.time()
        if rec is not None and not rec.get("state_reset"):
            self.data["disparados"] += 1
            rec["last_seen"] = now
            rec["count"] = rec.get("count", 1) + 1
            self._persist()
            return {"repeat": True, "key": key, "count": rec["count"],
                    "first_seen": rec["first_seen"], "last_seen": now,
                    "verdict": "repeat_guard_disparado: same (tab,expression) "
                               "seen again without a recorded state change; "
                               "return cached result or move to next hypothesis"}
        # First sight, or first sight after a state reset: record and proceed.
        if rec is not None and rec.get("state_reset"):
            rec["state_reset"] = False
            rec["count"] = 1
            rec["first_seen"] = now
            rec["last_seen"] = now
        else:
            self.data["expressions"][key] = {"tab": str(tab), "first_seen": now,
                                             "last_seen": now, "count": 1}
        self._persist()
        return {"repeat": False, "key": key, "count": 1,
                "first_seen": now, "last_seen": now,
                "verdict": "first_sight: proceed"}

    def check_url(self, url: str, tab: str | int | None = None) -> dict:
        # Run 10: repeat key includes the tab so distinct sources (fontes)
        # probing the same URL get distinct repeat namespaces. Without this,
        # an engine probe on /api/Addresss is blocked as a repeat of a prior
        # G2 probe on the same URL.
        key = url_hash(url) + "|" + str(tab if tab is not None else "")
        rec = self.data["urls"].get(key)
        now = time.time()
        if rec is not None:
            # A state change on the owning tab re-arms this URL: the next
            # identical call is a legitimate first sight again, not a repeat.
            state_reset = bool(rec.get("state_reset"))
            if not state_reset:
                self.data["disparados"] += 1
                rec["last_seen"] = now
                rec["count"] = rec.get("count", 1) + 1
                self._persist()
                # count already includes this sighting, so report it as such.
                return {"repeat": True, "key": key, "count": rec["count"],
                        "verdict": "repeat_guard_disparado: same URL seen again "
                                   "without a recorded state change"}
            rec["state_reset"] = False
            rec["count"] = 1
            rec["first_seen"] = now
            rec["last_seen"] = now
        else:
            self.data["urls"][key] = {"url": url, "tab": str(tab) if tab is not None else None,
                                      "first_seen": now, "last_seen": now, "count": 1}
        self._persist()
        return {"repeat": False, "key": key, "verdict": "first_sight: proceed"}

    def state_changed(self, tab: str | int) -> dict:
        """Record that tab state changed; re-arms repeat verdicts for that tab.

        Both expressions and URLs recorded for this tab are reset to a fresh
        first-sight count, since a state change is exactly the signal that a
        repeated call is no longer a repeat.
        """
        tab = str(tab)
        cleared = 0
        now = time.time()
        for rec in self.data["expressions"].values():
            if rec.get("tab") == tab and rec.get("count", 1) > 1:
                rec["count"] = 1
                rec["state_reset"] = True
                rec["last_seen"] = now
                cleared += 1
        url_rearmed = 0
        for rec in self.data["urls"].values():
            if rec.get("tab") in (None, tab) and rec.get("count", 1) > 1:
                rec["count"] = 1
                rec["state_reset"] = True
                rec["last_seen"] = now
                url_rearmed += 1
        self.data.setdefault("state_changes", {})[tab] = now
        self._persist()
        return {"state_reset_for_tab": tab, "expressions_rearmed": cleared,
                "urls_rearmed": url_rearmed}

    def stats(self) -> dict:
        return {"disparados": self.data.get("disparados", 0),
                "expressions_tracked": len(self.data["expressions"]),
                "urls_tracked": len(self.data["urls"])}


# ------------------------------------------------------- P0.2 blob store

def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def log_dispatch(state_dir: str | Path, method: str, route: str, status,
                 kind: str = "deliberate", note: str = "") -> dict:
    """P1.a: append one gated dispatch to STATE/request_log.csv via RequestLogger.

    kind must be 'deliberate' (agent-initiated probe) or 'automatic'
    (browser-automatic traffic). route must be WITHOUT query/IDs. Returns the
    row plus the csv path so callers can confirm persistence.
    """
    if RequestLogger is None:
        return {"logged": False, "reason": "request_logger_unavailable"}
    csv_path = Path(state_dir) / "request_log.csv"
    log = RequestLogger(str(csv_path))
    row = log.record(method, route, status, kind=kind, note=note)
    log.save()
    return {"logged": True, "path": str(csv_path), "row": row,
            "total": log.totals()["total"]}


def store_blob(state_dir: str | Path, content: str | bytes,
               preview_chars: int = 400) -> dict:
    """Persist large output to STATE/blobs/<sha256>; return {ref, preview, size, sha256}.

    Never returns the full content inline.
    """
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = _sha256_bytes(data)
    blob_dir = Path(state_dir) / "blobs"
    blob_dir.mkdir(parents=True, exist_ok=True)
    blob_path = blob_dir / digest
    if not blob_path.exists():  # download-once friendly: identical content reused
        blob_path.write_bytes(data)
        os.chmod(blob_path, 0o600)
    text = data.decode("utf-8", errors="replace")
    return {
        "ref": f"STATE/blobs/{digest}",
        "blob_path": str(blob_path),
        "preview": text[:preview_chars],
        "size": len(data),
        "sha256": digest,
    }


# ------------------------------------------- P0.3 download-once artifacts

def store_artifact(state_dir: str | Path, name: str, content: str | bytes) -> dict:
    """Download-once: store an artifact under STATE/artifacts/ only if new.

    Returns {ref, path, size, sha256, downloaded: bool} where downloaded is
    False when the identical artifact (by sha256) already existed.
    """
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = _sha256_bytes(data)
    art_dir = Path(state_dir) / "artifacts"
    art_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)[:120]
    path = art_dir / f"{digest[:12]}_{safe}"
    downloaded = not path.exists()
    if downloaded:
        path.write_bytes(data)
        os.chmod(path, 0o600)
    return {"ref": str(path), "path": str(path), "size": len(data),
            "sha256": digest, "downloaded": downloaded}


# ------------------------------- P0.4 STATE persistence with confirmation

def persist_state(state_dir: str | Path, name: str, obj) -> dict:
    """Persist JSON state under STATE/ with chmod 0600 and a {path, sha256}
    confirmation object. Proves the write by reading the file back."""
    state = Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    path = state / name
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(payload + "\n", encoding="utf-8")
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    readback = path.read_text(encoding="utf-8")
    digest = _sha256_bytes(readback.encode("utf-8"))
    ok = json.loads(readback) == obj
    return {"path": str(path), "sha256": digest, "mode": oct(path.stat().st_mode & 0o777),
            "persisted": ok, "bytes": len(readback.encode("utf-8"))}


# ------------------------------------------------------------- CLI + tests

def synthetic_selftest(state_dir: str | Path) -> dict:
    """Offline synthetic validation of all five P0 pieces (no target traffic)."""
    sd = Path(state_dir)
    results: dict = {}

    # P0.5 scope enforcer
    scope = ScopeAllowlist(["localhost:3000"])
    try:
        scope.check("http://localhost:3000/api/users")
        results["scope_allowed"] = True
    except ScopeError:
        results["scope_allowed"] = False
    try:
        scope.check("http://evil.example.com/x")
        results["scope_rejected_outsider"] = False
    except ScopeError:
        results["scope_rejected_outsider"] = True

    # P0.1 repeat guard (expression + url)
    guard = RepeatGuard(sd / "tool_guard.json")
    first = guard.check_expression("tab1", "fetch('/api/me').then(r=>r.json())")
    second = guard.check_expression("tab1", "fetch('/api/me').then(r=>r.json())")
    guard.state_changed("tab1")
    third = guard.check_expression("tab1", "fetch('/api/me').then(r=>r.json())")
    url_a = guard.check_url("http://localhost:3000/api/me")
    url_b = guard.check_url("http://localhost:3000/api/me")
    results["repeat_guard"] = {
        "first_not_repeat": first["repeat"] is False,
        "second_is_repeat": second["repeat"] is True,
        "third_not_repeat_after_state_change": third["repeat"] is False,
        "url_first_not_repeat": url_a["repeat"] is False,
        "url_second_is_repeat": url_b["repeat"] is True,
        "disparados": guard.stats()["disparados"],
        "mode_0600": (sd / "tool_guard.json").stat().st_mode & 0o777 == 0o600,
    }

    # P0.2 blob store
    big = "x" * 5000
    blob = store_blob(sd, big)
    results["blob_store"] = {
        "has_ref": blob["ref"].startswith("STATE/blobs/"),
        "size": blob["size"] == 5000,
        "preview_capped": len(blob["preview"]) <= 400,
        "full_content_inline": big in json.dumps(blob),
        "mode_0600": os.stat(blob["blob_path"]).st_mode & 0o777 == 0o600,
        "dedup_same_content": store_blob(sd, big)["sha256"] == blob["sha256"],
    }

    # P0.3 download-once
    art1 = store_artifact(sd, "main.bundle.js", "console.log(1)")
    art2 = store_artifact(sd, "main.bundle.js", "console.log(1)")
    results["download_once"] = {
        "first_downloaded": art1["downloaded"] is True,
        "second_cached": art2["downloaded"] is False,
        "same_sha": art1["sha256"] == art2["sha256"],
    }

    # P0.4 state persistence
    conf = persist_state(sd, "ids_AUTH.json", {"lane": "AUTH", "hypothesis_ids": ["h1"]})
    results["state_persistence"] = {
        "path_set": bool(conf["path"]),
        "sha256_set": len(conf["sha256"]) == 64,
        "persisted_true": conf["persisted"] is True,
        "mode_0600": conf["mode"] == "0o600",
    }

    results["all_ok"] = all([
        results["scope_allowed"], results["scope_rejected_outsider"],
        results["repeat_guard"]["first_not_repeat"],
        results["repeat_guard"]["second_is_repeat"],
        results["repeat_guard"]["third_not_repeat_after_state_change"],
        results["repeat_guard"]["url_first_not_repeat"],
        results["repeat_guard"]["url_second_is_repeat"],
        results["repeat_guard"]["mode_0600"],
        results["repeat_guard"]["disparados"] == 2,  # second expr + second url
        results["blob_store"]["has_ref"],
        results["blob_store"]["size"],
        results["blob_store"]["preview_capped"],
        not results["blob_store"]["full_content_inline"],
        results["blob_store"]["mode_0600"],
        results["blob_store"]["dedup_same_content"],
        all(results["download_once"].values()),
        all(results["state_persistence"].values()),
    ])
    return results


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Dany tool guard self-test (offline, no target traffic)")
    ap.add_argument("--selftest", metavar="STATE_DIR", required=True,
                    help="run synthetic self-test against a fresh STATE dir")
    args = ap.parse_args()
    report = synthetic_selftest(args.selftest)
    print(json.dumps(report, indent=2))
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
