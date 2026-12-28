# Autopilot Run 22 — wiring report

## Scope and path

Path check passed: PWD equals `/home/wilkhp29/workroot/bugbounty-opencode`; SHA-256 of `STATE/run12-report.md` is `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea` (`STATE/path-check.md`). `SCOPE_DECISION` was absent from `STATE/SCOPE.md`; defaulted to **ESTRITA**. Existing explicit Run 16 strict authorization remains active. The registry records this missing-field/default fact.

## Registry

`STATE/class-registry.json` (mode 0600): 17 entries — 0 ready, 6 unresolved, 2 historical tested-negative/non-vulnerability outcomes, 9 not implemented. No scope-mismatch entries. Historical status is not a claim of current revalidation. The basket-item row preserves Run16's historical confirmed verdict in `last_verdict`; its state is not `ready` because current isolated runner/wiring and fresh-run evidence contract were not verified.

## Wiring gate and launch

Wiring command: `python3 scripts/bb_autopilot.py --max-wall-seconds 30 --max-requests 30 --scope-from STATE/SCOPE.md --registry STATE/class-registry.json --dry-run --wiring-test`.
Observed: `blocked-por-wiring`, exit 5, 0 ready classes, 0 dispatches, 0 evidence artifacts. This fails the required >=2 classes + evidence + budget-stop test. Per Phase 2f, the real 1800s/800-request launch was not run. No target traffic was sent by autopilot; request budget used: 0. This is not a successful wiring test.

Driver `scripts/bb_autopilot.py` supports path/scope check, registry parsing, explicit ready filtering, runner path validation, timeouts, dry-run, and compact JSON summaries. It does not magically wrap legacy scripts in current-session fixture ownership or prove aggregate request counts; counts remain unknown if a runner omits its counter. No class was falsely marked ready to make the wiring gate pass.

## Per-class state

- `bola_basket_item`: historical Run16 confirmed evidence; not ready for orchestration without isolated current runner.
- `bola_basket`, `bola_addresses`, `sensitive_data_api_users`: unresolved/needs exact active class probe reconciliation.
- `zero_star_feedback`: non-vulnerability/challenge completion only; not security finding.
- `empty_user_registration`: empty request returned 400 and challenge #25 moved by attempt; not security vulnerability.
- `stored_xss_feedback`: unresolved, no observed execution and sink not established.
- `business_logic_quantity`: unresolved, Run18 negative create 500; error body/item ID unavailable.
- Not implemented: login_sqli, admin_registration, reset_password_test_owned, csrf_browser, clickjacking, multiple_likes (#54), jwt_forge, api_only_xss (#2), reflected_xss_search (#66).

## Benchmark and findings

No Run22 before/after scoreboard snapshot was taken because wiring failed before any target dispatch. The last recorded baseline from Run19/Run20 context is 12/118; Run22 result is **not measured**, not “12/118 to 12/118”. New confirmed security findings: 0. New candidates/tested-negatives: 0. No classes were executed. Historical unresolved states remain unresolved.

## Limitations and next work

No browser/provider/RAG action; no target request; no writes to target objects. Request count for this run is 0 for autopilot. Registry coverage is inventory, not proof of complete coverage. Implement dedicated callable/budget-aware wrappers first for the highest-value safe classes (fresh-fixture BOLA with recorder integration and controlled basket business logic), then stored XSS with BrowserOracle plus observed render sink, followed by CSRF/clickjacking and #54 only after exact owned-object route mapping. Preserve ESTRITA; do not recommend LAB_CONTROLADO solely to broaden coverage, since it would permit mutation of shared/preexisting data contrary to the user's active strict rule.
