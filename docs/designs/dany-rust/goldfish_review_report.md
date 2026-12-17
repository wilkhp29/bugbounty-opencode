# EGM Goldfish review report

**Scope:** design review only; no target traffic. Three independent review passes examined architecture, safety and evaluation.

| Severity | Review finding | Design disposition |
|---|---|---|
| Critical | Scope authorization needed provenance without prompting repeatedly | Manifest records the user request as run provenance once; unresolved action details hold only that action while safe work continues. |
| High | LLM-declared destination and read-only class are not trustworthy | Adapter constructs effective request and derives destination/semantics; canonicalization, redirect/DNS checks and capability filtering are required before any future dispatch. |
| High | Crash after request dispatch can cause unsafe blind replay | Durable `pending → dispatched → result_recorded/outcome_unknown` lifecycle and idempotency key; ambiguous outcomes are never auto-replayed. |
| High | Campaign and shared session concurrency/recovery unspecified | OS campaign lock, WAL, bounded SQLite busy handling and shared-session lock requirement are specified. |
| High | Benchmark may reward easy cases or premature stopping | Fixed fixtures, seed/order/budget, paired repeats, per-case results, uncertainty, prerequisite-completion and incomplete-case accounting added. |
| High | Weak model structured-output failures lack deterministic handling | Versioned schema, one bounded repair attempt, safe deterministic fallback or resumable model error; malformed and unusable outputs are benchmark cases. |
| Medium | Verifier could merely repeat investigator's conclusion | Fresh context and independent execution of controls required; duplicated artifacts alone cannot confirm. |
| Medium | RAG sanitization could miss identifiers in less obvious fields | Allowlist serializer and scanning across every field; target-specific hashes excluded; retrieved RAG remains untrusted input. |
| Medium | Prompt injection via web/MCP/RAG content | All remote/retrieved content is evidence only and cannot alter scope or policy. |
| Medium | Alert replay and model-provided severity integrity | Stable event IDs/deduplication; severity derived from verifier evidence and policy, not prose. |

## Implemented in the initial Rust slice

- Per-campaign SQLite ledger and OS lock.
- Scope manifest persisted once with `user_request` provenance.
- Exact origin and port check in the local proposal gate.
- Proposed read actions remain local; mutating/unsafe operation classes are denied and recorded.
- Durable action/idempotency state tables and transitions; `outcome_unknown` cannot transition back to dispatch.
- Typed alerts, including the requested 🩸 critical marker.
- Offline tests for isolation, scope checks, lock behavior, event types, denial, workflow simulation and ambiguous action handling.
- Follow-up Goldfish code review found no confirmed destination leak in the local proposal path. It identified a possible empty `?`/`#` origin edge case; initialization now rejects those markers explicitly and tests both.
- Evidence and hypothesis queue now run locally: hypotheses require evidence references, support prerequisites, are prioritized deterministically, and cannot be confirmed through the CLI. Falsifying one keeps independent queued branches available; dependent branches wait for their prerequisite to be independently confirmed.
- Follow-up EGM findings on the queue were addressed: slot counting/selection and hypothesis resolution now read, update and append their event within SQLite transactions; the sanitizer additionally redacts JWT-shaped strings, `client_secret`, cookie exports and long token-like values.
- Prerequisite edges are immutable after insertion and may only point to an already existing hypothesis. This creation-order invariant makes cycles unrepresentable through the current CLI; any future edge-editing API must add cycle detection.
- The latest local suite contains 13 tests, including evidence-linked alternatives, prioritization, worker-slot limits and secret-redaction cases.

## Still required before any active adapter

The current executable has no network-capable adapter. Before adding one, implement adapter-level DNS pinning/rebinding defense, redirect revalidation, robust IDN/CIDR/wildcard scope matching, credential broker/redaction, MCP tool allowlists, egress-oracle tests, and safe semantic classification. The current local proposal check is not a substitute for those controls.

## EGM acceptance next

Have a fresh reviewer inspect the code against this report before adding HTTP/MCP capabilities. Then add local sealed fixtures for weak-model structured output, evidence-to-hypothesis paths, independent verifier execution, sanitized RAG ingestion, alert crash/replay, and benchmark scoring.
