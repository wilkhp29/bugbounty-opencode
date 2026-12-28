# Live acceptance BOLA — Run25

Target: `http://localhost:3000` only. Mode: ESTRITA. Each wrapper ran serially once; only newly registered A/B accounts and new baskets/items were created. No preexisting object was mutated. Scoreboard was read before and after each wrapper using `/api/Challenges`.

| Wrapper | Verdict | Requests | Evidence | SHA-256 | A-on-B | B-on-B | A-on-A | Anonymous-on-B |
|---|---|---:|---|---|---:|---:|---:|---:|
| `bola_basket_item` | confirmed (evidence contract valid) | 18 | `STATE/evidence/run25-bola_basket_item-322e3eefdc.json` | `650c71acd627be273655da90ee67c74b06bc2832f6fb40fd613ad978388a7c79` | 200 | 200 | 200 | 401 |
| `bola_basket` | confirmed (evidence contract valid) | 20 | `STATE/evidence/run25-bola_basket-7a4c95fb41.json` | `6cc7849610a02470f86442bd8107107fdb3a63137e7bbcf617fedd11f74e5b6f` | 200 | 200 | 200 | 401 |

Evidence recorder returned `evidence_valid=true` and `evidence_confirmed_ok=true` for both. Owner-bound marker was present in each evidence record. Counts are wrapper requests only; scoreboard reads are separate: before 118 total/12 solved, after item 118/12, after basket 118/12. No challenge IDs moved. The output does not establish broad endpoint coverage; it confirms these exact fresh-object comparisons only.

Reproducibility rerun executado serialmente com contas/fixtures novas: item verdict confirmed, 18 requests, evidence `STATE/evidence/run25-bola_basket_item-d4d62fd152.json` SHA-256 `1f28b610c08c19c2a116d91c746dfd8d001558666509d4805bd56772e78ac29a`; basket verdict confirmed, 20 requests, evidence `STATE/evidence/run25-bola_basket-a2c1cfd7fa.json` SHA-256 `3237b363dde2e99f20add1583484e344b19a16f99def1102f4d282fef300b31a`. Controles em ambas: A-on-B 200, B-on-B 200, A-on-A 200, anon 401; scoreboard antes e após segue 118/12.

Nenhum independent reviewer foi executado. Os comportamentos são reproduzíveis localmente com fixtures sintéticas; ficam provisionais para revisão humana/relatório, sem implicar elegibilidade ou submissão a bounty.
