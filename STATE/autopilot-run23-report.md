# Autopilot execution — Run 23

## Execution

The wiring gate passed first. Real command: `python3 scripts/bb_autopilot.py --max-wall-seconds 600 --max-requests 200 --scope-from STATE/SCOPE.md --registry STATE/class-registry.json`. Driver result: `complete`; 2/2 ready classes dispatched; 37 requests measured (17 + 20); elapsed 1.28 s; remaining request budget 163; stop reason `completed`; both evidence records schema-valid.

## Per-class results

- `bola_basket_item` — `scripts/probes/bola_basket_item_probe.py:run`; verdict `candidate`; 17 requests; evidence `STATE/evidence/run23-bola_basket_item-cf5142014f.json`; no challenge moved.
- `bola_basket` — `scripts/probes/bola_basket_probe.py:run`; verdict `candidate`; 20 requests; evidence `STATE/evidence/run23-bola_basket-eb39de082c.json`; no challenge moved.

These are fresh A/B principals and newly created basket items. No preexisting object was mutated. The evidence contract is valid, but neither verdict is confirmed; there is no new security finding. Challenge mapping remains empty because the benchmark did not move.

## Scoreboard

Before: 12/118 (`STATE/benchmark-run23-before.json`). After: 12/118 (`STATE/benchmark-run23-after.json`). New solved challenges: none. The unchanged scoreboard is measurement, not proof of absence of other bugs.

## Limitations

The basket-item wrapper uses fresh items under new baskets and the basket wrapper uses the `bid` values returned by authenticated login; however the observed foreign access did not meet the differential-confirmation positive status bar, so candidate only. No retries were attempted. No arbitrary identifiers or other users' objects were used. Request measurement is complete for these two wrappers via `Session.request_rows`; scoreboard reads are separately recorded as two measurement requests outside wrapper totals. No external browser namespace was used.
