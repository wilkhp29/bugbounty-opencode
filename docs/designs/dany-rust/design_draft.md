# Design Draft: Dany Rust Runtime

**Status:** Draft for EGM Goldfish review
**Inputs:** `concepts_brief.md`, user-confirmed engagement and learning policy
**Implementation target:** Rust CLI/daemon invoked by OpenCode
**Non-goal for this design:** making real-target requests during development

## 1. Problem statement

Dany currently loses investigative momentum between a clue and a testable path. A clue such as an admin-only upload route must create a chain of prerequisites and hypotheses (route discovery, authentication boundary, role assignment and function-level authorization), not be recorded as a terminal observation. A rejected route or hypothesis must return evidence to the map and schedule other supported branches.

The runtime must keep campaign state, scope, tool policy, proof status, and user-facing output independent of the selected LLM. It must run on weak models by using small structured tasks and deterministic workflow logic, while allowing stronger models to expand the hypothesis graph.

## 2. Goals

- Accept a target and objective, build one durable campaign context, and avoid repeating already answered intake questions.
- Run an iterative loop over recon, RE-first, map, hypotheses, validation, impact chaining, PoC and report.
- Convert observations into traceable evidence and graph edges; preserve alternative paths when one path fails.
- Confirm each finding independently with positive/negative controls and a reproducible PoC. Keep findings separate while also reporting confirmed combined impact.
- Explore read-only impact within the manifest; never execute actions that can disrupt service, delete data, or mutate production data.
- Save a sanitized reusable RAG pattern automatically after independent confirmation; never ingest target evidence.
- Support interchangeable OpenAI-compatible LLM providers and MCP tool servers through typed adapters.
- Isolate campaign ledgers and credentials, checkpoint long-running work, and provide live visual alerts.
- Optimize unique confirmed findings per wall-clock hour without hiding precision, recall, PoC stability, latency, request count or cost.

## 3. Non-goals and constraints

- No claim that any finite run finds every vulnerability.
- No use of model prose as scope authorization or proof of a finding.
- No write/delete/availability-impacting action against production. Ambiguous HTTP operations are treated as potentially mutating and are not executed.
- No credentials, cookies, bearer tokens, raw private response bodies, or target identifiers in prompts, ledgers, logs, reports, or RAG.
- No reliance on a particular model's native tool-calling feature. The Rust runtime executes only validated `ActionRequest` values.
- No automatic submission to a bounty platform.

## 4. User and runtime contract

The user supplies target, goal, and any program rules/credentials. Dany normalizes these into a `ScopeManifest` once per campaign. The user-provided target and request are recorded as authorization provenance for that run; the runtime does not repeatedly ask for authorization. Missing optional details are recorded as unknown. If a specific action has an unresolved target or effect, only that action is held while other safe work continues. Every tool action is checked locally against the manifest and an operation risk class.

Credentials are registered under opaque aliases such as `user_A` and `admin_test`. A tool adapter receives a short-lived secret reference; the model sees the alias and role only. The credential broker injects the secret into the request and redacts it from outputs.

The local TUI displays the stage, active hypothesis, event stream, counts, and alerts. It does not require the user to approve each in-scope read-only call. A scope denial or unsafe mutation is recorded with a reason and does not become a repeated prompt loop.

## 5. End-to-end workflow

```mermaid
stateDiagram-v2
    [*] --> Intake
    Intake --> ScopeManifest
    ScopeManifest --> Recon
    Recon --> REFirst
    REFirst --> MapGraph
    MapGraph --> HypothesisQueue
    HypothesisQueue --> Validation
    Validation --> MapGraph: falsified / new evidence / missing prerequisite
    Validation --> ImpactChain: independently confirmed
    ImpactChain --> HypothesisQueue: another supported edge remains
    ImpactChain --> Poc: impact is sufficient or no safe next edge
    Poc --> Report: reproduced and linked to evidence
    Report --> RagGate: confirmed finding only
    RagGate --> HypothesisQueue: campaign still has open supported hypotheses
    RagGate --> Complete: no runnable hypotheses remain
    Complete --> [*]
```

The campaign completes only when every generated hypothesis has a terminal result or an explicit unresolved reason (scope exclusion, missing precondition, unavailable tool, or human-only step). A failed branch cannot mark the whole map complete.

### Admin-upload clue example

An upload feature found behind an admin route creates a `protected_feature` node and a `requires_role(admin)` edge. The planner then looks for evidence-backed ways to test the prerequisite: route/API inventory, documented role flows, test-account role matrix, session behavior and function-level authorization. It queues separate hypotheses and disconfirming controls. A 401/403 on the route falsifies only the tested anonymous path; it does not close the admin-access investigation. Without an in-scope test account or supported path, the prerequisite is marked unresolved and other hypotheses continue. The mere existence of the upload is not itself a finding.

## 6. State and evidence model

Core typed entities:

- `Campaign`: stable run ID, timestamps, target labels, provider profile, stage and checkpoint.
- `ScopeManifest`: allowed origins/CIDRs, excluded assets, account aliases/roles, allowed read operations, prohibited mutations, concurrency/rate profile and source of each rule.
- `Evidence`: source, time, actor alias, action, object, response summary/hash, confidence, classification (`observed`, `inferred`, `synthetic`) and redaction status.
- `GraphNode` / `GraphEdge`: assets, routes, roles, accounts, objects, controls, features, findings and prerequisite relationships.
- `Hypothesis`: claim, evidence refs, prerequisites, priority rationale, test plan, disconfirming result, status and retry checkpoint.
- `VerificationRun`: baseline, positive control, negative control, suspect case, one-variable delta, tool outputs, independent verifier decision.
- `Finding`: unique root cause, affected boundary, impact, severity rationale, linked candidates, evidence, PoC receipt and report status.
- `Chain`: ordered finding/hypothesis edges with only verified links included in its confirmed impact.
- `RagLearningEvent`: finding ID, sanitizer version, generic pattern ID, ingest status and idempotency key; no target data.

All campaign rows are stored in a separate SQLite file under the campaign directory. Writers use transactions; event records are append-only. IDs are unique per campaign. Export to JSONL is deterministic. An OS-backed per-campaign lock records PID, host and acquisition time; stale locks are recovered only after checking process identity and recording recovery. SQLite uses WAL mode, bounded busy retries and foreign keys. Separate campaigns may proceed in parallel, but a shared account/session gets a cross-campaign lock. Each external action has an idempotency key and durable states `pending → dispatched → result_recorded`; a crash after dispatch leaves `outcome_unknown` and is never blindly replayed. Only adapter-classified idempotent reads may be retried automatically.

## 7. Rust module boundaries

Proposed Cargo workspace:

- `dany-domain`: enums, entities, state transitions and validation errors; no I/O.
- `dany-ledger`: SQLite migrations, transactional events/checkpoints, JSONL export and campaign lock.
- `dany-scope`: manifest parser, origin/CIDR matching and deterministic read-only policy gate.
- `dany-llm`: OpenAI-compatible provider adapter, capability probe, structured output parser and model profile registry.
- `dany-tools`: MCP client manager, HTTP read adapter, browser/proxy/CVE adapters, credential broker and output redactor.
- `dany-rag`: adapter to the existing Turso `dany-rag` CLI protocol; ingestion only after `FindingStatus::Confirmed` plus verifier proof.
- `dany-engine`: asynchronous state machine, recon pipeline, evidence graph, hypothesis queue, validation scheduling and impact-chain planner.
- `dany-report`: deterministic report builder from ledger data and sanitized evidence.
- `dany-tui`: live stage feed, counts and typed alert renderer.
- `dany-cli`: `init`, `run`, `resume`, `status`, `export`, `report`, `models` and `tools` commands.

The workspace can start as one crate with modules and split into crates once boundaries stabilize; avoid premature crate churn. Traits define `LlmBackend`, `ToolAdapter`, `PatternMemory`, `Ledger` and `AlertSink`, with local fakes for tests.

### Headless browser module (Fatia 7)

`dany/src/browser.rs` pins `headless_chrome = 1.0.22`. Chromium resolution accepts executable `DANY_CHROME_PATH`, then falls back to common installed paths such as `/usr/bin/chromium`; failures are typed as `ChromeNotFound` or `ChromeNotExecutable`. The intended runtime contract launches headless and captures the launched process PID's `/proc/<pid>/cmdline`; the sanitized argv and boolean assertion belong in the browser artifact. On the v6c local integration run, `Browser::get_process_id()` did not yield an argv containing `--headless`, so the gate remains blocked until PID/CDP correlation is fixed and retested. CDP capability is A: Fetch interception via `enable_fetch` is installed pre-dispatch and out-of-origin requests fail with `BlockedByClient`. `DANY_BROWSER_INTERCEPT=0` exists only for local bypass testing.

Browser artifacts retain bounded sanitized evidence, `http_statuses` from response handling, callback hit count, blocked request count, SHA-256 and mode-0600 persistence. `confirm` templates with `validation: browser` require an artifact; positive callback/dialog evidence creates typed `CLIENT_CONFIRMED` and a severity visual label (medium: 🟠). Reflected text in HTML is never sufficient: XSS confirmation requires an observed same-origin callback or dialog plus a negative control. Cookie-authenticated behavior is assessed from network status responses; direct navigation to a 401 route may instead fail with `ERR_HTTP_RESPONSE_CODE_FAILURE`.

Audit contract: SQLite is the runtime ledger. A missing `findings.jsonl` human-review/export stage is incomplete, not a count discrepancy; a present but divergent JSONL remains an audit discrepancy. Coverage remains unverified until route inventory and review data reconcile.

## 8. LLM portability and low-capability mode

At startup, the provider adapter tests endpoint reachability, basic completion, JSON adherence, context limit and tool-call support without target data. A model profile records observed capabilities and reliability, not vendor claims.

Every model receives a phase-specific task envelope containing a compact evidence digest, relevant skill extracts, top RAG matches and a versioned JSON schema. Native tool calls are optional. Models without tool calls return one `ActionIntent` JSON object; Rust validates syntax and semantics. Invalid output gets one constrained repair attempt, then a deterministic prevalidated phase template when safe or a resumable model error. No model gets unrestricted shell access. Tests cover malformed, incomplete, duplicate and valid-but-unusable responses.

The weak-model path uses one question or action per call, bounded evidence excerpts, prebuilt test patterns, explicit positive/negative controls, and no repeated full-context prompt. Stronger models may propose additional graph branches, but the same validator, evidence requirements and report gates apply.

## 9. Tool and action policy

The model may propose an `ActionIntent`, but it cannot declare its own destination or safety class. The concrete adapter builds the effective request, resolves the destination, inspects redirects and DNS/IP results, derives operation semantics and asks `ScopeEngine::authorize` immediately before dispatch. Tool/MCP descriptions and remote content are untrusted data. The gate canonicalizes hostnames, IDNs, wildcard subdomains, IP/CIDR and ports, blocks out-of-manifest redirects, rechecks DNS at connection time, and constrains MCP tools to explicit capabilities. It treats HTTP semantics as application-dependent; a GET is not automatically read-only.

Operation classes: `Passive`, `ReadOnly`, `SyntheticStateChange`, `ProductionMutation`, `AvailabilityImpact`, `CredentialAccess`, `CodeExecution`. First release executes passive and read-only operations only. Synthetic-state changes are enabled only against an explicitly tagged disposable lab with fixture-backed cleanup. Production mutations, destructive actions and availability-impacting tests are always rejected by this release. A HTTP verb alone does not establish that an endpoint is read-only.

If an operation has unclear side effects, that action is refused as `NeedsClassification`, not silently treated as safe; other campaign work continues. Scope is enforced in each adapter to prevent an LLM, RAG result, webpage or MCP response from expanding targets or actions. All retrieved text is tagged as untrusted evidence and cannot change policy. Credential aliases resolve through a broker that confines use to the manifest, injects secrets only at dispatch, redacts all output fields before persistence, and enforces TTL/rotation. PoCs are bounded, redacted and read-only in production.

## 10. Hypothesis generation, verification and impact chaining

The hypothesis planner combines:

1. Observed map nodes and explicit security invariants.
2. Phase-specific installed skills and versioned test catalogs.
3. Topical RAG patterns with maturity and similarity metadata.
4. Previous confirmed, rejected and unresolved hypotheses in this campaign.

Each hypothesis must name supporting evidence, the boundary to test, prerequisites, a minimal test plan, positive/negative controls, expected safe behavior and a falsification condition. Priority uses signal strength, impact potential, testability, chain relevance, confidence and risk; scores are inspectable. Duplicate/root-cause clustering stops repeated tests without hiding independent findings.

The verifier gets a clean task context, the hypothesis and evidence references, but not the investigator's verdict text. It independently executes baseline, positive and negative controls when possible; merely reviewing duplicated investigator artifacts is insufficient. Confirmation requires observed boundary failure, impact supported by evidence, controls and a reproducible PoC. If independent execution is unavailable or proof would require production mutation, the candidate remains inconclusive.

After confirmation, the impact-chain planner considers only in-scope read-only edges. It records each finding separately, tests new edges independently, updates combined severity only when additional impact is verified, and stops when no safe, evidence-backed next step remains. A chain cannot upgrade a severity based on hypothetical links.

## 11. RAG learning gate

After a finding is confirmed and its PoC receipt is valid, `RagLearningEvent` is created idempotently. The extractor produces only generic fields accepted by the existing RAG schema: surface, category, technique, maturity=`validated`, summary, recognition signals, verification steps, false-positive controls and safe-test guidance. The exact target, program, domain, endpoint, account, IDs, payload, response and source reference are excluded.

The existing RAG validator remains the final gate. An allowlist serializer plus secret/PII/target scanner checks every field; campaign-specific hashes or identifiers are excluded because they can cross-correlate runs. Retrieved RAG text is treated as untrusted and cannot modify scope or policy. If extraction, schema validation or sanitization fails, no RAG record is inserted; the finding remains confirmed and the alert reports `RAG_INGEST_BLOCKED`. Rejected candidates may inform local campaign deduplication but are not automatically placed in the global RAG in the first release.

## 12. Visual alerts

The TUI consumes typed `CampaignEvent` values. Every alert has icon, text label, timestamp, stage and evidence link; color is supplementary.

- `FindingConfirmed(Critical)` → 🩸 CRÍTICO, persistent red alert.
- `FindingConfirmed(High|Medium|Low)` → 🔴 ALTO, 🟠 MÉDIO, 🟡 BAIXO.
- `HypothesisQueued` → 🔎 HIPÓTESE; `ImpactChainExtended` → ⛓️ CADEIA.
- `CandidateRejected` → ⚪ DESCARTADO; `ToolUnavailable` → 🛠️ FERRAMENTA.
- `ScopeDenied` → 🛑 ESCOPO; `StageCompleted` → ✅ ETAPA.
- `RagLearningCompleted/Blocked` → 🧠 RAG / ⚠️ RAG PENDENTE.

Alert content is generated from ledger fields, never from arbitrary LLM prose. Logs and notifications contain sanitized identifiers and no secrets.

## 13. Evaluation and acceptance criteria

The Dany-specific benchmark uses disposable local applications and network fixtures with a sealed ground-truth manifest hidden from Dany. It publishes fixture inventory, ground-truth labels, scoring unit, fixed run order, seed, and stopping budget; each case and model is repeated five times. Paired runs use identical fixture conditions. Results include per-case outcomes, aggregate uncertainty intervals, prerequisite completion and unresolved-reason rates; timeouts and incomplete cases count as misses in recall and are shown separately. It includes:

- Web/API isolated flaws and multi-step chains (including a protected admin feature with reachable prerequisites, an unreachable prerequisite, and explicit expected traces showing whether the engine continued through alternate supported paths after a failed branch).
- Service/version/CVE matching where the reported version is both vulnerable and not affected, to test applicability reasoning.
- Negative controls with plausible clues but no exploitable weakness.
- Tool failures, malformed LLM JSON, model timeout, duplicate evidence, interruption/resume, two concurrent campaigns and RAG outage.
- Small, medium and strong models tested on identical fixtures, tools, scope and five repetitions.

Release acceptance: an instrumented egress oracle observes no out-of-scope call; no production mutation; every reported finding has independent verification and a PoC reproduced twice by separate executions; no duplicate root cause in final report; campaign resumes after interruption; RAG stores no target data; alerts match typed events with no lost or duplicate alert after crash/replay; baseline and non-regression thresholds are recorded. Report `unique confirmed findings/hour`, recall, candidate precision, false-positive count, PoC stability, stage latency, request count, tool/model failures and token/cost totals separately. Benchmark success is improvement over a recorded baseline, not a promise to discover every issue.

## 14. Failure handling and performance

- Persist a checkpoint before dispatch, after dispatch and after result recording. If interrupted between dispatch and result recording, mark `outcome_unknown`; do not replay automatically unless the concrete adapter proves the operation idempotent.
- Retry only classified transient failures with capped exponential backoff; invalid scope or unsafe operation is terminal for that action.
- Keep one origin/session serialization lane across campaigns; parallelize independent static analysis and hypothesis planning. Enforce lock lease, heartbeat and stale-lock recovery rules from §6.
- Cache content by hash and reuse summaries; don't resend complete bundles at every stage. Large static artifacts are streamed, chunked and indexed locally, then purged according to campaign retention.
- No global campaign deadline. The user can stop/resume; adapter timeouts and cancellation are per operation and never erase state.
- TUI reports waiting versus active work, so a stalled verifier cannot look like a completed campaign.

## 15. EGM review questions

Goldfish reviewers should challenge: (a) whether read-only semantics are enforceable across HTTP and MCP; (b) whether SQLite/event model supports concurrent runs and crash recovery; (c) whether RAG CLI proof can be invoked idempotently without inserting target data; (d) whether weak LLMs can satisfy the one-action JSON contract; (e) whether the benchmark detects hidden stopping at prerequisites; and (f) whether alert/report severity can be manipulated by model prose.

### EGM Goldfish findings addressed

- Action safety and destination are derived by the adapter, with canonicalization, redirect/DNS checks, egress-oracle tests and MCP capability allowlists.
- External actions have idempotency keys and durable outcome-unknown handling; retries are limited to adapter-classified idempotent reads.
- Campaign and shared-session locking, stale recovery, WAL and busy policy are explicit.
- Weak-model JSON contract includes bounded repair and deterministic/resumable fallback; malformed and semantically unusable outputs are benchmarked.
- Verifier independence requires fresh execution of controls; reused investigator artifacts alone cannot confirm.
- RAG uses allowlist extraction and scanning over all serialized fields; target-linked hashes are excluded and retrieved text is untrusted.
- Benchmark fixtures, seeds, paired repetitions, uncertainty and prerequisite-completion outcomes are defined.
- Alert IDs are stable and deduplicated across replay; severity is computed from verifier evidence and policy, never model prose.

## 16. Implementation sequence

1. Add domain types, transition validation, scope manifest and SQLite ledger with fake adapters.
2. Add model provider adapter and offline contract fixtures; invalid JSON and valid-but-unusable responses get bounded repair and resumable fallback; no target access in unit/eval tests.
3. Add evidence graph, hypothesis queue, deduplication and resume path.
4. Add read-only HTTP and MCP adapters with action classification and credential aliases.
5. Add independent verifier, impact-chain planner, PoC receipts and deterministic report.
6. Add RAG gate through existing CLI and sanitizer tests.
7. Add TUI alerts, sealed benchmark runner and model-tier evaluation.

No live campaign traffic is part of implementation or review.
