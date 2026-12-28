# Run 2 — Validação do Loop (sintético, FASE 3)

Data: 2026-12-27. Execução: `python3 scripts/bb_loop.py --run-id accept-15b --state-dir /tmp/opencode/loop-accept2 --budget-requests 15 --budget-seconds 300 --budget-cost-usd 1.0 --mode BB --max-iterations 15 --seed 7`

## Critérios

- [x] **Loop rodou 15 hipóteses sem intervenção:** `iterations: 15`, `requests_used: 15` — evidência: saída JSON do bb_loop.py + `world.json` (iteration=15).
- [x] **Parou por budget:** `stop_reason: "budget-requests"` (15/15 requests usados) — evidência: saída + world.json.
- [x] **Classifier A/B filtrou:** cada action passou por `classify()`; findings registrados têm `classe` (A/B) — evidência: findings.jsonl com campo `classe: "B"`.
- [x] **Complex-B = 0 budget (≤1 request):** class B actions têm `max_requests: 1` (verificado por `classify({"oracle_pos": "x"}, {}, "BB")` → `max_requests: 1`); no loop, B só gasta 1 request de confirmação — evidência: test_classifier_ab.test_class_b_in_bb_zero_budget_rule.
- [x] **Relatório saiu com cobertura separada:** observações (15) separadas de findings (3) em arquivos distintos (`observations.jsonl` vs `findings.jsonl`) — evidência: ls do state dir.
- [x] **Sem tráfego real ao alvo:** executor synthetic (`SyntheticExecutor`, seed 7) — nenhum HTTP ao alvo; gate CLI chamado 15x com URLs localhost:3000 mas sem rede (dispatch simulado) — evidência: bb_loop.py SyntheticExecutor docstring + request_log.csv (kind=deliberate, gate:navigate).
- [x] **Loop não pediu próximo passo:** saída é JSON puro (summary), sem perguntas — evidência: saída do comando.

## Observações adicionais

- **Memory entre runs:** 2ª execução no mesmo state dir registrou skips sem repetir actions (test_memory_skips_prevent_repeat, test_observation_memory.test_acceptance_second_run_no_repeat).
- **Saturação:** test_saturation_after_k_without_signal confirma parada após K=10 iterações sem finding/observação nova.
- **Violations:** chamadas diretas a browse_* fora de execute_via_gate registradas em violations.jsonl (test_register_violation_appends).
- **Custo estimado:** $0.001/request → $0.015 para 15 requests (world.cost_usd).

## Veredicto

**Loop validado: SIM.** 15 hipóteses rodadas sem intervenção, parou por budget, classifier A/B ativo, Complex-B com budget mínimo, cobertura separada (observations vs findings).
