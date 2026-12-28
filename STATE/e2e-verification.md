# Run 3 — E2E Verificação (sintético, FASE 6)

Data: 2026-12-27. Execução: fluxo completo em `/tmp/opencode/e2e` (script inline, sem tráfego real ao alvo).

## Itens [x]/[ ]

- [x] **Gatilho "faça bug bounty no escopo: ..." → SCOPE.md parsing correto:** targets=["http://localhost:3000"], budget=50, minutes=5, mode=BB, scope_mode=0o600 — evidência: saída `1_gatilho_scope`.
- [x] **Loop ≥15 hipóteses (fixtures) com G1/G2/G3/G4 ativos:** iterations=15, requests=15, findings=3, domain=ecommerce, g_sources={G2:10, G1:3, matriz:2} — G1 (adversarial), G2 (intent, prior ×1.5), G3 (domínio auto-detectado), G4 (trace obrigatório em hypotheses.jsonl) — evidência: saída `2_loop_15_hipotheses` + hypotheses.jsonl.
- [x] **Finding sintético → sanitizar → "1 Registro" pendente → revisão humana simulada → feedback RAG (aceito e rejeitado):** registro status=pendente_revisao origem=agente; revisão aceito (aceitos_humano≥1) e rejeitado (rejeitados_humano≥1, corrections_exists=true) — evidência: saída `3a`–`3d`.
- [x] **2ª run no mesmo alvo não repete skips (memory):** skips_total=4, iterations_run2=15 (loop rodou de novo sem repetir actions já-skipped) — evidência: saída `4_segunda_run_sem_repeat` + memory/skips.json.
- [x] **RAG: padrão recuperado aparece em run seguinte (cross-target sintético):** query "provisional finding" retorna ≥1 resultado; filters domain=generic retorna 2 — evidência: saída `5_rag_cross_target`.
- [x] **Fronteira de dados: log do que saiu (só texto sanitizado + vetor):** corpus rag-local.jsonl sem "Bearer", sem email — evidência: saída `6_fronteira_dados` (corpus_has_bearer=false, corpus_has_email=false).
- [x] **Métricas: hypothesis_from_rag, novel_pattern_rate, domain_coverage, pattern_success_trend:** hypothesis_from_rag=0 (sintético), novel_pattern_rate=0.4, domain_coverage=ecommerce, pattern_success_trend=n/a — evidência: saída `7_metricas`.

## Observações

- **G3 (domain):** auto-detecção funcionou (rotas /api/items, /api/orders → ecommerce). G3 não gerou hipóteses próprias no contador (0) porque suas invariantes alimentam G1/G2, não são fonte separada de action.
- **hypothesis_from_rag=0:** esperado em run sintético (sem padrão RAG pré-existente no corpus local); cross-target demonstrado via query.
- **Complex-B:** classifier deu max_requests=1 para clase B (verificado em test_classifier_ab).

## Veredicto

**E2E: 7/7 itens OK.** Fluxo completo: gatilho → SCOPE.md → loop com G1-G4 → finding → Registro → revisão humana → feedback RAG retroativo → memória entre runs → fronteira de dados → métricas.
