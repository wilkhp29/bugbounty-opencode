# Run 3 — Relatório Final (raciocínio de especialista, fluxo 04, E2E)

Data: 2026-12-27. Pré-requisito atendido: Run 2 com loop rodando sintético (STATE/run2-report.md).

## 1. G1–G4 + domains: OK

| Fonte | Script | Testes | Integração ao loop |
|---|---|---|---|
| G1 (adversarial intent) | bb_adversarial_intent.py | 7 | 10 perguntas de premissa do autor por rota; hipótese `{premissa_do_autor, probe_minimo, oracle_pos, oracle_neg, impacto_estimado, reasoning_trace, fonte:"G1"}` |
| G2 (intent extraction) | bb_intent_extract.py | 9 | WB → STATE/intent.json; BB → STATE/intent-inferred.json; prior ×1.5 no scorer |
| G3 (domain library) | bb_domains.py | 9 | 5 domínios (ecommerce, saas, fintech, auth, generic) + unknown; auto-detecção por rotas |
| G4 (reasoning trace) | bb_hypotheses.py | 9 | Schema estendido hypotheses.jsonl; hipótese sem trace NÃO entra no loop |

**Domain library:** 5 domínios, 30 invariantes total (ecommerce 9, saas 6, fintech 5, auth 6, generic 3 + unknown fallback). Cada invariante: `{nome, descricao, onde_se_aplica, como_testar, oracle_pos, oracle_neg, premissa_do_autor}`.

**Evidência de integração:** run sintético `g1234b` → g_sources={G2:9, matriz:2, G1:1}; E2E `e2e-run1` → g_sources={G2:10, G1:3, matriz:2}, domain=ecommerce.

## 2. Fluxo 04 integrado: SIM

**Evidência:** STATE/e2e-verification.md (7/7) + test_fluxo04.py (10 testes OK).

- **5a. descoberta → Registro:** `register_finding()` sanitiza finding e insere em STATE/registro.jsonl com `origem=agente, status=pendente_revisao` — evidência: test_register_sanitizes, test_register_writes_registro.
- **5b. RAG aprende já:** insert no corpus + `update_score +1` — evidência: test_register_rag_learns (score ≥2.0).
- **5c. revisão humana:** `human_review()` com decisões aceito/rejeitado/duplicado/falso_positivo/inconclusivo — evidência: test_human_review_aceito/rejeitado.
- **5d. feedback retroativo:** rejeitado → `update_score -1` + `mark_review rejected` + STATE/rag-corrections.md — evidência: test_human_review_rejeitado_retroactive (score decrements), test_corrections_ledger_on_rejection.
- **5e. contagens separadas:** `tally_counts()` → confirmados_agente, aceitos_humano, rejeitados_humano, duplicados, falsos_positivos, inconclusivos, pendentes — evidência: test_tally_separate_counts.
- **5f. contrato do diagrama preservado:** humano decide o que segue para correção (status vira aceito/rejeitado só via human_review, nunca automático).

## 3. RAG feedback + correção retroativa: SIM

- **Feedback positivo:** finding aceito → score +1 (via update_score no register).
- **Feedback negativo:** finding rejeitado → score -1 + human_review=rejeitado +rag-corrections.md.
- **Evidência:** test_human_review_rejeitado_retroactive (antes/depois score), test_corrections_ledger_on_rejection, E2E `3d_feedback_retroativo` (corrections_exists=true).

## 4. E2E: 7/7 itens

Detalhes em STATE/e2e-verification.md. Todos os itens com evidência de comando/saída.

## 5. Cobertura: blocked/unresolved

- **GAP-LLM-STREAM** (Run 1): 9Router SSE não parseado pelo runtime Rust — não bloqueia o loop Python (executor synthetic), mas `plan-hypotheses` do runtime falharia com modelo que streama.
- **GAP-PLUGIN-SPAWN** (Run 1): spawnSync do gate no hook do plugin — loop chama gate CLI via subprocess diretamente, não afetado.
- **Adapter RAG Rust:** bridge local funciona; delegação ao `dany-rag` binary fica para GAP-RAG-1..5 corrigidos no Rust.
- **hypothesis_from_rag=0 em run sintético:** esperado (sem corpus RAG pré-existente local); cross-target demonstrado via query.
- **Complex-B em BB:** max_requests=1 aplicado (classifier), mas probe real de classe B precisaria de execução browser (Run futuro com browse_* via gate).

## 6. Declaração

**"A partir desta integração, 'faça bug bounty no escopo: ... regras: ...' dispara descoberta autônoma, G1–G4, classifier A/B, loop, sanitização, fluxo 04, aprendizado no RAG."**

Evidência da declaração:
- Gatilho → SCOPE.md parsing: E2E item 1 (ok=true).
- Descoberta autônoma: loop 15 hipóteses sem intervenção (E2E item 2).
- G1–G4 ativos: g_sources com G1/G2/matriz (E2E item 2 + g-sources.json).
- Classifier A/B: classify() com classe A/B + max_requests (test_classifier_ab).
- Loop: bb_loop.py run_loop() com budgets, saturação, memory (test_loop).
- Sanitização: sanitize() antes de RAG/Turso/IA (test_rag_bridge TestSanitize).
- Fluxo 04: register_finding → human_review → feedback (test_fluxo04, E2E 3a-3d).
- Aprendizado no RAG: insert + update_score + retroactive -1 (E2E 3b, 3d).

## 7. Limitações

- **Complex-B em BB = 0% de budget adicional:** classe B em black box recebe ≤1 request de confirmação (max_requests=1); sem execução browser real, probes de classe B não são executados de fato.
- **"Classe nova" sem WB = 0%:** hipóteses de classe nova (sem white-box) dependem de inferência BB (G2 infer_bb), que é heurística, não garantia.
- **Cold start:** primeira run sem memory/patterns tem prior padrão (p_vuln=0.5); UCB explora classes não-tried.
- **Cross-target depende de Turso:** bridge local é fallback; RAG Rust sem namespace não isola por target.
- **Dependência de revisão humana para feedback forte:** retroactive feedback (-1) só dispara via human_review; sem revisão humana, padrões ficam com score neutro.

## 8. Próximo passo DECLARADO

**Run 4 (futuro) — Execução real com browse_* via gate:**

1. Wiring do plugin dany-gate com o loop (execute_via_gate chama browse_* reais via OpenCode).
2. Executor browser real (substituir SyntheticExecutor por chamadas browse_navigate/browse_eval via gate).
3. Corrigir GAP-PLUGIN-SPAWN (spawnSync absoluto + stderr capture) e GAP-LLM-STREAM (parser SSE).
4. Probe real de classe B (Complex-B) com ≤1 request de confirmação.
5. Métricas reais: hypothesis_from_rag > 0 após corpus RAG populado; pattern_success_trend com trends reais.
