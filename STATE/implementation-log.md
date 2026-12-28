# Run 2 — Implementation Log (Run 2, FASE 1)

Data: 2026-12-27. Todos os scripts em `scripts/` (PROJECT_ROOT). Cada um com schema + >=6 testes + teste de aceitação sem tráfego real.

| Arquivo | Testes | Testes OK | Aceitação OK | Timestamp (UTC) |
|---|---|---|---|---|
| bb_rag_bridge.py | 20 (test_rag_bridge.py) | sim | sim (insert->query roundtrip) | 2026-12-27T23:20Z |
| bb_scope_enforcer.py | 7 (test_scope_enforcer.py) | sim | sim (in/out scope consistency) | 2026-12-27T23:22Z |
| bb_classifier_ab.py | 10 (test_classifier_ab.py) | sim | sim (mixed hypotheses A/B) | 2026-12-27T23:24Z |
| bb_matrix_generate.py | 8 (test_matrix_generate.py) | sim | sim (2x1x2x2=8 dedup) | 2026-12-27T23:26Z |
| bb_oracle_library.py | 7 (test_oracle_library.py) | sim | sim (full library walk) | 2026-12-27T23:28Z |
| bb_scorer.py | 10 (test_scorer.py) | sim | sim (formula recomposition) | 2026-12-27T23:30Z |
| bb_observation_store.py | 6 (test_observation_memory.py) | sim | sim (3-obs roundtrip) | 2026-12-27T23:32Z |
| bb_memory.py | 7 (test_observation_memory.py) | sim | sim (2nd run no repeat) | 2026-12-27T23:32Z |
| bb_loop.py | 10 (test_loop.py) | sim | sim (15 hipóteses sintéticas) | 2026-12-27T23:35Z |

**Total suíte: 229 testes, OK** (`python3 -m unittest discover -s scripts -p 'test_*.py'`).

## Schemas (resumo)

- **bb_rag_bridge**: `PatternEntry {id, surface, category, technique, maturity, summary, domain, complexity, result, source, recency_ts, human_review, score}`. Persiste em `STATE/rag-scores.json` + `STATE/rag-local.jsonl` (chmod 0600). `sanitize()` remove Bearer/tokens/emails/chaves.
- **bb_scope_enforcer**: lê `STATE/SCOPE.md` TARGETS → `ScopeAllowlist`. `check_url` → `{in_scope, url, host, reason?}`.
- **bb_classifier_ab**: `classify(h, world, mode)` → `{oracle_observavel, superficie_triggerable, classe: A|B, budget_ok, mode, max_requests, reason}`. A = ambos true; B em BB = max 1 request.
- **bb_matrix_generate**: `generate_matrix(world, methods, classes, limits)` → fila dedup `[(route, method, classe, limite)]`. Fontes: world.routes, world.endpoints, world.observations.
- **bb_oracle_library**: `STATE/oracles.json` com 9 classes (authz, input, encoding, csrf_origin, upload, workflow, api_schema, disclosure, business_logic). Cada oracle: `{oracle_pos, oracle_neg, identidade_valida, o_que_nao_conta}`.
- **bb_scorer**: `score(h)` → `p_vuln × impacto × 1/max(1,custo) × novelty_bonus × curiosity_ucb`; `curiosity_ucb = sqrt(log(N)/n_classe)`; `rank()` ordena desc.
- **bb_observation_store**: append-only `STATE/observations.jsonl` `{id, timestamp_utc, source, endpoint, method, evidencia_sanitizada, ref_blob, confidence}`.
- **bb_memory**: `STATE/memory/patterns.json` (hits/misses) + `skips.json` (skip_key = sha256[16] de route|method|classe|limite).
- **bb_loop**: `run_loop(state_dir, run_id, budgets...)` → loop completo; `execute_via_gate` chama `bb_browse_gate.py`; `register_violation` para browse_* diretos; `chain_propose` stub; saturação K=10; recovery via world.json.

## Bugs corrigidos durante a implementação

1. `bb_rag_bridge.sanitize`: padrão genérico de header consumia "Bearer" antes do padrão específico → reordenado (específico primeiro).
2. `bb_scope_enforcer`: `ScopeAllowlist` usa `entries`, não `allowed_hosts` → corrigido.
3. `test_classifier_ab`: expectativa de classes errada (h3 sem oracle é B, não A) → corrigido no teste.
4. `bb_loop`: actions da matriz sem `id` faziam `rank()` não mapear de volta → adicionado `id = skip_key(...)` estável.

## Validação sintética do loop (FASE 3)

`python3 scripts/bb_loop.py --run-id accept-15 --state-dir /tmp/opencode/loop-accept --budget-requests 15 --budget-seconds 300 --mode BB --max-iterations 15`

Resultado: 15 iterações, 15 requests, 3 findings provisionais, 15 observações, stop_reason=budget-requests, saturated=false. Artefatos: world.json, findings.jsonl, observations.jsonl, memory/skips.json (5 keys), request_log.csv (gate dispatches logged como deliberate).
