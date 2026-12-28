# Run 2 — Relatório (bridge RAG, pipeline core, loop autônomo)

Data: 2026-12-27. Pré-requisito atendido: Run 1 com infra OK e interfaces mapeadas (STATE/run1-report.md).

## 1. Bridge RAG

**Status: OK (com GAP-RAG contornado localmente)**

`scripts/bb_rag_bridge.py` implementa:
- `sanitize(text)`: remove Bearer/tokens/cookies/PII/chaves (5 padrões regex, determinístico) — testado com fixtures contendo segredos.
- `insert(entry_sanitized)`: grava padrão com metadata `{domain, class(complexity), result, source, recency_ts, human_review}` em `STATE/rag-scores.json` + corpus `STATE/rag-local.jsonl` (chmod 0600).
- `update_score(pattern_id, delta, domain)`: incrementa/decrementa taxa_sucesso; delta negativo = feedback retroativo.
- `query(context, filters, top_k)`: retrieval local com rank = score × recency-decay × domain-bonus; filtros domain/category/surface/maturity.
- `mark_review(pattern_id, decision)`: accepted (+1) / rejected (-1, retroativo).

**GAP-RAG registrados (herdado da Run 1, todos contornados pelo bridge local):**
- GAP-RAG-1: `ingest` do Rust exige proof envelope → bridge tem insert direto para heurísticos.
- GAP-RAG-2: `learn` só incrementa → bridge tem update_score com delta negativo.
- GAP-RAG-3: sem delete → bridge zera score localmente.
- GAP-RAG-4: sem namespace → bridge mantém domain como prior de retrieval.
- GAP-RAG-5: metadata não filtrável → bridge filtra localmente.

**Cross-target:** depende de Turso (o bridge local é o fallback declarado). Quando o RAG Rust for estendido, o bridge delega via adapter hooks.

**Testes: 20 OK** (test_rag_bridge.py), incluindo aceitação insert→query.

## 2. Scripts do core

**Status: 9/9 criados** (todos estavam MISSING na Run 1):

| Script | Testes | Aceitação |
|---|---|---|
| bb_rag_bridge.py | 20 | insert→query roundtrip |
| bb_scope_enforcer.py | 7 | in/out scope consistency |
| bb_classifier_ab.py | 10 | mixed A/B hypotheses |
| bb_matrix_generate.py | 8 | dedup 2×1×2×2=8 |
| bb_oracle_library.py | 7 | full library walk (9 classes) |
| bb_scorer.py | 10 | formula recomposition + UCB |
| bb_observation_store.py | 6 | 3-obs roundtrip |
| bb_memory.py | 7 | 2nd run no repeat |
| bb_loop.py | 10 | 15 hipóteses sintéticas |

**Suíte total: 229 testes OK** (`python3 -m unittest discover -s scripts -p 'test_*.py'`, 21s).

Detalhes em STATE/implementation-log.md.

## 3. Loop rodou 15 hipóteses sem intervenção

**Status: SIM**

Evidência: `python3 scripts/bb_loop.py --run-id accept-15b --budget-requests 15 --budget-seconds 300 --mode BB --max-iterations 15 --seed 7` →

```json
{"run_id": "accept-15b", "iterations": 15, "requests_used": 15,
 "cost_usd": 0.015, "findings": 3, "observations": 15,
 "stop_reason": "budget-requests", "saturated": false}
```

- Parou por budget (budget-requests), não por crash.
- Classifier A/B ativo (findings têm campo classe).
- Complex-B = ≤1 request (max_requests: 1 verificado).
- Cobertura separada: observations.jsonl (15) vs findings.jsonl (3).
- Sem tráfego real: SyntheticExecutor (seed 7).
- Loop não pediu próximo passo (saída JSON pura).

Detalhes em STATE/loop-acceptance.md.

## 4. Integração com o que existe (FASE 2)

- **Chamadas LLM via 9Router rota nexo-free-hacking:** disponível via `DANY_LLM_BASE_URL=http://127.0.0.1:20128/v1` + `DANY_LLM_MODEL=nexo-free-hacking` (runtime Rust). Gap conhecido: SSE não parseado (GAP-LLM-STREAM da Run 1) — não bloqueia o loop sintético.
- **Embeddings via Ollama BGE-M3:** `http://127.0.0.1:11434`, modelo bge-m3, 1024 dims — usado pelo dany-rag para embed de patterns.
- **Estado: STATE/ como verdade:** loop lê/escreve world.json, observations.jsonl, findings.jsonl, memory/. Sync para SQLite Rust documentado: contrato = Python escreve JSONL; runtime lê via `dany-runtime observe/hypothesize` ou Python lê SQLite direto (interfaces.md Run 1).
- **Métricas via "Estudos e avaliação":** `study_metrics.py` lê JSONL de stdin (agregações puras) — integrável ao relator de run.
- **Integridade via "Saúde e auditoria":** `dany_health.py --context-only` → JSON com samples/missing/over_budget; `opencode_integrity.py --guard-stdin|--session|--history` verificados.
- **Relato sanitizado alimenta "1 Registro":** findings.jsonl com `status: provisional_accepted_by_agent` é o insumo; origem=agente, pendente de revisão humana (contrato do fluxo 04 preservado — humano decide o que segue para correção).

## 5. O que falta

- **GAP-LLM-STREAM** (Run 1): parser SSE no llm.rs — necessário para plan-hypotheses do runtime (não bloqueia o loop Python).
- **GAP-PLUGIN-SPAWN** (Run 1): spawnSync do gate no hook do plugin — não bloqueia o loop (loop chama o gate CLI diretamente via subprocess).
- **Adapter RAG Rust:** bridge local funciona; delegação ao `dany-rag` binary fica para quando GAP-RAG-1..5 forem corrigidos no Rust.
- **Chain engine real:** `chain_propose` é stub (proposta única); Run 3 G1-G4 vão expandir.

## 6. Próximo passo DECLARADO

**Run 3 — Raciocínio de especialista, integração fluxo 04, E2E:**

1. `scripts/bb_adversarial_intent.py` (G1): 10 perguntas de premissa do autor antes de gerar hipóteses; cada hipótese G1 com `{premissa_do_autor, probe_minimo, oracle_pos, oracle_neg, impacto_estimado, reasoning_trace, fonte: "G1"}`.
2. `scripts/bb_intent_extract.py` (G2): WB extrai `{intencao_declarada, validacao_presente, validacao_ausente, invariante_esperada, invariante_nao_checada}` por rota → STATE/intent.json; BB infere de comportamento → STATE/intent-inferred.json. Prior ×1.5 no scorer.
3. `STATE/domains/` (G3): ecommerce.json, saas.json, fintech.json, auth.json, generic.json com invariantes; auto-detecção de domínio por rotas/params.
4. `STATE/hypotheses.jsonl` schema estendido (G4): `{id, premissa_do_autor, raciocinio, fonte, evidencia_origem, oracle_pos, oracle_neg, impacto, probe_minimo, status, retrieved_patterns}` — hipótese sem trace não entra no loop.
5. Plugar G1-G4 no bb_loop.py (priorizar G1/G2 ×1.5, consultar G3, G4 obrigatório) + STATE/g-sources.md.
6. Fluxo 04: finding confirmado → sanitizar → "1 Registro" (origem=agente, pendente_revisao) → RAG aprende (insert + update_score +1) → revisão humana → feedback retroativo (update_score -1, human_review=rejeitado) → STATE/rag-corrections.md; contagens separadas.
7. E2E sintético: gatilho→SCOPE.md, loop ≥15 hipóteses com G1-G4, finding→Registro→revisão→feedback RAG, 2ª run sem repeats, RAG cross-target, fronteira de dados, métricas.
8. Relatório STATE/run3-report.md com declaração de autonomia.
