#!/usr/bin/env python3
"""bb_oracle_library — STATE/oracles.json per vulnerability class (Run 2,
FASE 1e).

Classes and their oracle pairs:
  authz          object / function / role / tenant
  input          injection (SQLi, XSS, SSTI, command, LDAP, NoSQL)
  encoding       DOM / response encoding
  csrf_origin    CSRF / origin validation
  upload         upload / download / import / export
  workflow       replay / boundary / state machine
  api_schema     mass assignment / schema
  disclosure     errors / secrets / info leak
  business_logic pricing / quantity / coupon / workflow abuse

Each oracle entry:
  {oracle_pos, oracle_neg, identidade_valida, o_que_nao_conta}

The library is a pure data module: it seeds STATE/oracles.json on first
use and answers lookups by class. No network, no target data.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ORACLE_CLASSES = {
    "authz": {
        "object": {
            "oracle_pos": "Requesting another user's object returns that object's data (200 with owner field of the other user).",
            "oracle_neg": "Requesting another user's object returns 403/404 or a generic error, or the requester's own object only.",
            "identidade_valida": "Two distinct test accounts (owner A, viewer B) both authenticated.",
            "o_que_nao_conta": "Same response for both users because both see the same PUBLIC data.",
        },
        "function": {
            "oracle_pos": "A function reachable only by role X succeeds when called as role Y (state change observed).",
            "oracle_neg": "The function rejects role Y with 403 or leaves state unchanged.",
            "identidade_valida": "Accounts for each role exist and are fresh (test-owned).",
            "o_que_nao_conta": "Endpoint returns 200 but performs no state change.",
        },
        "role": {
            "oracle_pos": "Privileged-only field/endpoint accessible with a lower-privileged account.",
            "oracle_neg": "Privileged fields/endpoints are hidden or rejected for lower roles.",
            "identidade_valida": "Role mapping verified (admin vs user) on both accounts.",
            "o_que_nao_conta": "UI hides the field but API still enforces server-side check.",
        },
        "tenant": {
            "oracle_pos": "Resource from tenant X readable/writable using tenant Y's credentials.",
            "oracle_neg": "Cross-tenant access rejected (403/404) or scoped to the caller's tenant.",
            "identidade_valida": "Two tenants provisioned with known boundaries.",
            "o_que_nao_conta": "Shared public templates that are tenant-agnostic by design.",
        },
    },
    "input": {
        "injection": {
            "oracle_pos": "Injected payload changes server behavior (error-based, boolean, time-based, or reflected execution).",
            "oracle_neg": "Payload treated as inert data; identical behavior to baseline.",
            "identidade_valida": "Baseline request with inert payload recorded for diff.",
            "o_que_nao_conta": "Payload echoed but never interpreted (no execution, no query change).",
        },
    },
    "encoding": {
        "dom": {
            "oracle_pos": "Payload executes in the DOM context (event handler, script src, or JS sink).",
            "oracle_neg": "Payload rendered as text (escaped entities) with no execution.",
            "identidade_valida": "Same payload tested in a controlled browser context.",
            "o_que_nao_conta": "Payload stored but rendered escaped on every observed path.",
        },
    },
    "csrf_origin": {
        "csrf": {
            "oracle_pos": "State-changing request succeeds without CSRF token or with attacker-chosen Origin.",
            "oracle_neg": "Request rejected without valid token / with unexpected Origin.",
            "identidade_valida": "Authenticated session cookie present; origin values controlled.",
            "o_que_nao_conta": "Token present but not validated server-side (still a finding) vs. cookie-only protection that works.",
        },
    },
    "upload": {
        "file": {
            "oracle_pos": "Uploaded file stored/served with attacker-controlled type or content (executes or renders).",
            "oracle_neg": "Uploaded file normalized/sanitized (type coerced, content scanned).",
            "identidade_valida": "Control upload with known-good file for diff.",
            "o_que_nao_conta": "Upload accepted with 200 but stored under a safe generated name and type.",
        },
    },
    "workflow": {
        "replay_boundary": {
            "oracle_pos": "Replaying or reordering steps produces a new/duplicated effect (double-spend, double-redeem).",
            "oracle_neg": "Replay/reorder is idempotent; state changes once.",
            "identidade_valida": "Idempotency baseline recorded (first application).",
            "o_que_nao_conta": "Server deduplicates by request id and returns the original effect.",
        },
    },
    "api_schema": {
        "mass_assignment": {
            "oracle_pos": "Undocumented field (e.g. is_admin, role) accepted and persisted, changing behavior.",
            "oracle_neg": "Undocumented fields ignored; documented fields behave as before.",
            "identidade_valida": "Baseline object state recorded before injection.",
            "o_que_nao_conta": "Field accepted in response echo but not persisted server-side.",
        },
    },
    "disclosure": {
        "errors_secrets": {
            "oracle_pos": "Error/verbose output leaks internals (stack trace, paths, secrets, internal hosts).",
            "oracle_neg": "Generic error messages; no internal detail disclosed.",
            "identidade_valida": "Baseline successful response recorded for comparison.",
            "o_que_nao_conta": "Verbose but non-sensitive messages (e.g. 'Invalid input').",
        },
    },
    "business_logic": {
        "pricing_quantity": {
            "oracle_pos": "Total price/quantity violates the stated invariant (negative qty, coupon stack, price < sum).",
            "oracle_neg": "Totals respect the invariant across tested combinations.",
            "identidade_valida": "Invariant stated from domain library; baseline cart recorded.",
            "o_que_nao_conta": "Discount applied by design (documented promotion) rather than a broken invariant.",
        },
    },
}


def ensure_oracles(state_dir: str | Path) -> dict:
    """Seed STATE/oracles.json if missing; return the library."""
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / "oracles.json"
    if not path.exists():
        payload = {"schema_version": 1, "classes": ORACLE_CLASSES}
        path.write_text(json.dumps(payload, indent=2))
    return json.loads(path.read_text())


def get_oracle(state_dir: str | Path, classe: str,
               sub: str | None = None) -> dict | None:
    """Look up one oracle. sub=None returns all sub-oracles of the class."""
    lib = ensure_oracles(state_dir)
    entry = lib["classes"].get(classe)
    if entry is None:
        return None
    if sub is None:
        return entry
    return entry.get(sub)


def main() -> int:
    ap = argparse.ArgumentParser(description="oracle library per class")
    ap.add_argument("--state-dir", default="STATE")
    ap.add_argument("--classe", help="oracle class (authz, input, ...)")
    ap.add_argument("--sub", help="sub-oracle key within the class")
    args = ap.parse_args()

    if args.classe:
        oracle = get_oracle(args.state_dir, args.classe, args.sub)
        if oracle is None:
            print(json.dumps({"error": "unknown class",
                              "classe": args.classe}))
            return 1
        print(json.dumps(oracle, indent=2))
    else:
        lib = ensure_oracles(args.state_dir)
        print(json.dumps({
            "schema_version": lib["schema_version"],
            "classes": sorted(lib["classes"]),
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
