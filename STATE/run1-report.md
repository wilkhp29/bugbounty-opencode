# Run 1 — Relatório (infra, interfaces, acceptance, próximo passo)

Data: 2026-12-27. Escopo: nenhum tráfego a alvo (só componentes internos + 1 chamada LLM de diagnóstico).

## 1. Infra

**Veredicto: OK (parcial em 2 gaps não-bloqueantes)**

| Componente | Status |
|---|---|
| OpenCode | OK |
| SQLite OpenCode | OK |
| 9Router (nexo-free-hacking) | OK parcial (GAP-LLM-STREAM: SSE mesmo com stream:false) |
| Provedor de IA | OK |
| Runtime Rust | OK |
| Ollama BGE-M3 | OK |
| Dany RAG Rust | OK |
| Turso Cloud | OK |
| Python utils (saúde, caderno, estudos, remediação) | OK parcial (study_metrics sem --help) |
| P0 harness (gate, plugin, logger, reserve_ids, scope) | OK parcial (GAP-PLUGIN-SPAWN: spawnSync falha no hook) |

**blocked-por-infraestrutura:** nenhum. Run 2 pode prosseguir.

## 2. RAG tem insert/update

**Resposta: PARCIAL (bridge necessária)**

- `insert`: EXISTE como `dany-rag ingest` mas exige proof envelope completo (finding confirmado + candidate verified + PoC). Não há insert direto para padrões heurísticos.
- `update`: EXISTE parcialmente como `dany-rag learn` (só incrementa, não decrementa). Sem `update_score` com delta negativo.
- `delete`: NÃO EXISTE para `dany_patterns`.
- `namespace`: NÃO EXISTE (sem campo domain/target no schema).

**Consequência:** Run 2 precisa de `bb_rag_bridge.py` com:
- `STATE/rag-scores.json` local para prior no retrieval (contorna GAP-RAG-5)
- `sanitize(text)` obrigatório antes de insert
- `update_score(pattern_id, delta)` local (decrementa para feedback retroativo)
- Insert direto via Turso SDK ou CLI para padrões heurísticos sem proof envelope

## 3. Dany.md atualizado

**Resposta: SIM**

Seções adicionadas (preservando o que existia):
- **IDENTIDADE:** linha 19 (agente de bug bounty autônomo)
- **GATILHO:** linha 24 ("faça bug bounty" + domínios + regras → pipeline, não perguntar)
- **PARSING:** linha 25 (TARGETS, RULES, BUDGET, MODE_HINT, CREDENTIALS → SCOPE.md chmod 0600)
- **DECISÕES FIXAS:** linhas 28-32 (STATE/ fonte de verdade, revisão provisória, Complex-B blocked-por-modo, "100%" por dimensão)
- **INVARIANTES:** linhas 33-42 (sanitização, finding com 5 componentes, browse via gate, fs proibido, test-owned, sem "100%" sem benchmark)
- **CONDIÇÕES DE PARADA:** linhas 43-47 (4 condições)
- **AUTO-BOOTSTRAP:** linha 48 (implementar engine ausente; só parar se P0/infra)
- **FORMATO DE SAÍDA POR RUN:** linha 49 (STATE/run<N>-report.md)

## 4. Gatilho validado

**Resposta: SIM**

11/11 critérios em `STATE/acceptance-trigger.md` com evidência. Parsing sintético extraiu targets/budget/mode corretamente; SCOPE.md criado com chmod 0600.

## 5. O que falta

### GAP-RAG (para Run 2)
- GAP-RAG-1: `ingest` exige proof envelope; sem insert direto para heurísticos
- GAP-RAG-2: `learn` só incrementa; sem decrement para feedback retroativo
- GAP-RAG-3: sem delete para `dany_patterns`
- GAP-RAG-4: sem namespace (cross-target depende de Turso compartilhado)
- GAP-RAG-5: metadata não filtrável por domain/complexity/result/source/recency_ts/human_review

### GAP-Infra (não-bloqueante)
- GAP-LLM-STREAM: 9Router retorna SSE mesmo com stream:false; runtime Rust não parseia
- GAP-PLUGIN-SPAWN: spawnSync do gate CLI falha dentro do hook do plugin (gate_parse_error)
- GAP-STUDY-METRICS: study_metrics.py sem --help

### P0 do harness (já implementado, precisa wiring)
- bb_browse_gate.py: OK (34 testes)
- plugin dany-gate: OK (tsc, marker, hook log) mas spawnSync falha no hook
- request_logger.py: OK (validate)
- bb_reserve_ids.py: OK (confirmation {path,sha256,mode})
- scope enforcer: OK (ScopeAllowlist, exit 11)

## 6. Próximo passo DECLARADO

**Run 2 — Bridge do RAG, Pipeline Core, Loop Autônomo:**

1. `scripts/bb_rag_bridge.py`: query/insert/update_score com sanitize obrigatório, STATE/rag-scores.json local, >=8 testes
2. `scripts/bb_scope_enforcer.py`: allowlist de SCOPE.md
3. `scripts/bb_classifier_ab.py`: classify(hipotese, world) → {oracle_observavel, superficie_triggerable, classe A|B, budget_ok}, >=8 testes
4. `scripts/bb_matrix_generate.py`: fila rota×método×classe×limite a partir de world, dedup
5. `scripts/bb_oracle_library.py`: STATE/oracles.json por classe
6. `scripts/bb_scorer.py`: score = P(vuln|features) × impacto × 1/custo × novelty × curiosity_ucb
7. `scripts/bb_loop.py`: --run-id --budget-requests --budget-seconds --budget-cost-usd; loop load world → actions → dedup → classify_ab → score → pick → execute_via_gate → world.update → memory.record → finding → chain_propose → save; saturated K=10
8. `STATE/observations.jsonl` append-only + `STATE/memory/{patterns.json,skips.json}`
9. Validação sintética: bb_loop.py com budget 15 hipóteses, 5 min, sem tráfego real

**Pré-requisito atendido:** infra minimamente OK, interfaces mapeadas em STATE/interfaces.md.
