# Autopilot wiring test — Run 23

Command used: `python3 scripts/bb_autopilot.py --max-wall-seconds 60 --max-requests 80 --scope-from STATE/SCOPE.md --registry STATE/class-registry.json --wiring-test`.

Observed driver result: complete; `wiring_ok=true`; two ready wrappers called via the named `run(ctx)` interface; 37 measured requests (17 + 20), 43 remaining; two valid evidence files; elapsed about 0.98s; stop reason `completed` (queue exhausted within budget). Exit code 0.

Evidence:
- `STATE/evidence/run23-bola_basket_item-f8249b5ebc.json` — candidate, schema valid.
- `STATE/evidence/run23-bola_basket-7e2f605676.json` — candidate, schema valid.

Important qualification: this wiring pass proves dispatch, contract consumption, request accounting, and evidence persistence. Both live verdicts are **candidate**, not confirmed. The BOLA positive oracle did not satisfy `confirm_differential`'s foreign-owner status criterion in this run; do not claim a confirmed BOLA finding. Fresh test accounts and basket items were created by the wrappers; no preexisting object was mutated. Queue completion is the observed stop reason; it did not exhaust the numeric request budget.
