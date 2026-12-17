# Dany Rust runtime (early build)

A new, local-first Rust runtime foundation for Dany. The old harness has been removed from this checkout; the Turso RAG crate and installed skills remain separate components.

## Current slice

The current vertical slice provides:

- `dany init`: creates a campaign folder, writes a one-time scope manifest and initializes an isolated SQLite ledger.
- `dany status`: reads campaign stage, event/action counts, and confirmed findings.
- `dany demo-cycle`: exercises the typed workflow stages against a local simulator only. It does not make HTTP, browser, MCP, shell, or target calls.
- `dany propose`: records a proposed action locally; exact-origin checks are applied and non-read-only operation classes are denied. No action is dispatched in this release.
- `dany observe`: stores sanitized campaign evidence.
- `dany recon-static`: fetches the origin and same-origin JS/CSS assets without following redirects, then records summarized routes and code signals.
- `dany plan-hypotheses`: generates evidence-linked security hypotheses with the configured OpenAI-compatible model.
- `dany hypothesize`, `hypotheses`, `next-hypothesis`, `resolve-hypothesis`: keeps evidence-linked alternatives and schedules the highest-priority runnable hypothesis.
- `dany validate-get <campaign> <hypothesis-id> <path>`: sends one unauthenticated, same-origin GET only to a route present in that hypothesis's evidence. It does not follow redirects, send cookies, or persist response bodies. Stack traces and credential-like JSON fields are candidate signals only; a single GET cannot confirm a finding. The CLI records them as unresolved until a class-specific control and independent reproduction exist.
- `dany findings`: lists persisted findings. The current slice has no independent verifier that can create them; `validate-get` records candidates/unresolved results only.
- OS file locking per campaign, SQLite WAL, idempotency key storage, typed action state transitions, and typed visual event labels.

This remains an early runtime, not a general vulnerability scanner. XSS, SQL injection, IDOR/BOLA, authenticated flows, CVE checks, impact chaining, reproducible PoCs, reporting, browser/MCP adapters, TUI, and proof-gated Turso RAG integration still need dedicated implementations.

## Build and run locally

```sh
cd dany
cargo test
cargo run -- init example.test --goal "local runtime smoke test" --root /tmp/dany-campaigns
cargo run -- demo-cycle /tmp/dany-campaigns/<campaign-id>
cargo run -- status /tmp/dany-campaigns/<campaign-id>
```

`example.test` is used for local-only smoke tests. `demo-cycle` never sends requests.

## Design and EGM review

- [Concept brief](docs/designs/dany-rust/concepts_brief.md)
- [Technical design draft](docs/designs/dany-rust/design_draft.md)
- [EGM review disposition](docs/designs/dany-rust/goldfish_review_report.md)


## Offline integrity checks

Use Python 3.11 or newer for the audit scripts. Run these commands from the project root.

```sh
python3 -m unittest discover -s scripts -p 'test_audit_report.py'
python3 scripts/audit_report.py /path/to/campaign
```

The audit command emits one JSON object for a supplied directory. Exit 0 means the checked records agree. Exit 1 indicates discrepancies or missing exports. Exit 2 indicates unreadable or malformed input. Use the JSON status even if the process returns a nonzero code. Do not rerun a completed check to turn a discrepancy into a success.

SQLite records the runtime stage. The optional STATE directory contains exported evidence. A SQLite-only simulation can finish with a missing inventory warning. The auditor cannot certify coverage or reproduce findings. It reads proof files to check hashes and never executes them.

New Unix campaign directories are private. Keep existing campaigns and environment files out of version control. The OpenCode profile installed in the user configuration directory is separate from this repository.

### Optional audit telemetry

The offline auditor reads STATE/tool_events.jsonl when present. Each line represents a terminal event. Use a unique event_id string, outcome (success, error, timeout or cancelled), integer duration_ms and optionally an integer tokens count attributed exclusively to this event. Never include arguments, credentials or response bodies.

Repeated IDs count once. Conflicting duplicates flag the report and the first measurement is retained. Cumulative tool time includes overlapping work and cannot be interpreted as campaign duration. Missing token counts produce a null total. Missing telemetry is reported as unavailable. The auditor does not collect events from OpenCode.
