# Run 4 — Relatório Final (contexto, LLM, permissões, plugin, primeiro tráfego real)

Data: 2026-12-27/28. Alvo: http://localhost:3000 (Juice Shop lab, `/api/*` routes). STATE da run real: `/tmp/opencode/run4-real2` (SCOPE.md 0600, allowlist localhost:3000).

## 1. Pré-real check (0a–0d) — STATE/pre-real-check.md

- **0a:** findings sintéticos NÃO entraram no Turso com result=confirmed (bridge insere `result=open`). Schema estendido com `synthetic` (bb_loop.py:463, bb_rag_bridge.py PatternEntry) e retrieval filtra `synthetic=true` por padrão (bb_rag_bridge.py query).
- **0b:** E2E 7/7 já rotulado sintético em STATE/e2e-verification.md (título + corpo).
- **0c Turso: OK, sem GAP-TURSO.** `dany-rag status` → exit 0, 59 patterns, 0.33s; `query` → exit 0, 2.15s; `study save` → exit 0, "49 cartões salvos no Turso", 17.36s. Tabelas: `dany_patterns`, `dany_pattern_observations`, `dany_study_v1`, `dany_study_scores_v1`. Cross-target real depende do Turso (confirmado funcional).
- **0d Modelo servido:** anterior declarado `gpt-6-luna`; diagnóstico declarou `qwen/qwen4-35b-a3b-uncensored`; servido agora via 9Router: `nexo-free-hacking` (rotas p/ gpt-oss-120b ou qwen4-35b). **Conclusões de execução real anteriores são inválidas para este modelo; re-baseline a partir da Fase 4.**

## 2. Contexto: 213% → ≤32k — STATE/context-acceptance.md

- Antes: 68.181/32.000 (213,07%), 0 compactações, 18/18 amostras over_budget (`dany_health.py --context-only`).
- Causa raiz: histórico de sessão inflando o prompt sem sumarização + RAG sem cap (evidência: opencode_integrity.py:86-108 soma input+cache_read+cache_write; 0 linhas type='compaction').
- Correções (bb_context.py, 10 testes OK): cap RAG ≤10 padrões/≤200 tokens cada/≤2.000 total; histórico mantém últimas 8 ações + resumo; sanitização de prompt (strings >500 chars truncadas com blob-ref); hook de compactação `summary-compact` quando raw >32k.
- Depois: 3 ciclos de decisão ≤1.960 tokens (≤32k), compactação de histórico ativa (164 itens → 1 linha), G1 recebe premissa + 10 padrões RAG completos.

## 3. LLM: 5/5 válidas — STATE/llm-acceptance.md

- Inconsistência reproduzida: 1/5 falha (timeout 60s), latências 4,8–60s.
- **GAP-LLM-STREAM confirmado:** 9Router retorna SSE mesmo com `stream:false` (5/5 respostas da 2ª bateria vieram como `data:` chunks). Registrado GAP-9ROUTER (gateway ignora stream:false).
- Correções (bb_llm_client.py, 8 testes OK): retry backoff máx 3; validação de schema obrigatória (default + hypothesis schema); parser SSE acumulando deltas.
- Aceitação: **5/5 válidas** (≥4 exigido). G1/G2 não limitados por LLM.

## 4. Permissões e sanitização — STATE/permissions-check.md

- STATE/: 0775 → **0700**; STATE/*.md: 0664 → **0600**; STATE/wiring: 0700; rag/.env e SQLite já 0600 (mantidos).
- Sanitização testada com 2 fixtures fake (Bearer JWT, cookie session, api_key, email): **todos removidos** antes do corpus ([REDACTED:...] presente). Nada chegou ao RAG com segredo.

## 5. Plugin 4d: PASSOU — STATE/plugin-acceptance.md

- **Causa raiz do GAP-PLUGIN-SPAWN:** `resolve(__dirname, "../../../../scripts/...")` sobe 4 níveis → `/home/wilkhp29/workroot/scripts/bb_browse_gate.py` (não existe). Corrigido para 3 níveis (`../../../`) + cwd explícito PROJECT_ROOT + verdict `gate_spawn_error` + ABORT da tool em erro (nunca passa em dúvida) + violação em STATE/violations.jsonl.
- Sequência 4d (spawn idêntico ao plugin, cwd=PROJECT_ROOT): 3x fetch('/main.js') com expressões diferentes → 1º proceed (exit 0), 2º e 3º repeat_guard_disparado (exit 10), nenhum refetch; blob `STATE/blobs/28c2ba96...` ref+sha256+size+preview chmod 0600.
- tsc --noEmit OK.

## 6. Real run (Fase 5)

**Config:** budget 50 req / 600s / 0 destrutivas; SCOPE.md 0600 allowlist localhost:3000; modo BB; RealExecutor (HTTP via gate CLI; gate verdict obrigatório antes de qualquer saída de tráfego).

**Contas test-owned:** lab permite criação → canary1@test.local (id 29) e canary2@test.local (id 27) criadas; login `/rest/user/login` → JWT; identidade validada: `GET /api/Users/29` com token → 200 com email da conta; sem token → 401 (whoami funcional via /api/Users/{id}).

**Execução:** 22 iterações, 22 gate dispatches, **8 HTTP reais** (repeat guard bloqueou 14), stop=saturated, 2,1s.

Requests reais (método, endpoint, status, size):
| Método | Endpoint | Status | Bytes |
|---|---|---|---|
| GET | /api/Products | 200 | 26.405 |
| GET | /api/Quantitys | 200 | 7.628 |
| GET | /api/Deliverys | 200 | 266 |
| GET | /api/Recycles | 200 | 76 |
| GET | /api/Feedbacks | 200 | 1.734 |
| GET | /api/Addresss | 401 | 83 |
| GET | /api/BasketItems | 401 | 234 |
| GET | /api/Users | 401 | 234 |

**Hipóteses por fonte (22, todas com trace G4):** G2=11, G1=6, matriz=4, assumption=1, G3=0 (invariantes alimentam G1/G2), rag=0 (cold start local), anomalia=0, composicao=0.
**Classifier A/B:** classe B (public-data) recebeu budget_ok; **Complex-B = 0 budget adicional** (max_requests=1 por confirmação respeitado; nenhum probe de classe B além da confirmação).
**repeat_guard_disparados: 29** acumulados no tool_guard.json (guard funcionando; >0 = ok).
**fetches_deliberados: 8** (+5 na fase de reprodução) — todos via gate CLI, zero chamada direta.
**automatic_logged:** request_log.csv com 13 linhas da run (todas deliberate, gate:navigate:tab=loop). Zero page-loads automáticos nesta run (executor é HTTP direto pós-gate, não browser).

## 7. Findings REAIS (synthetic=false)

Todos com oracle+controle+identidade+impacto+reprodução; reproduzidos 1x (positivo vs controle):

| id | classe | superfície | oracle_pos | oracle_neg | identidade | impacto | reprodução |
|---|---|---|---|---|---|---|---|
| find-a0f6e0d8 | B | GET /api/Products | 200, 26.405B catálogo | — | anonymous | 3 | 200, 26.411B ✓ |
| find-4d143196 | B | GET /api/Quantitys | 200, 7.628B | — | anonymous | 3 | 200, 7.628B ✓ |
| find-a574ad9f | B | GET /api/Deliverys | 200, 266B | 500 c/ auth inválida | anonymous | 3 | 200 ✓, controle distingue |
| find-367ffbdb | B | GET /api/Recycles | 200, 76B | — | anonymous | 3 | 200, 76B ✓ |
| find-2d38bc72 | B | GET /api/Feedbacks | 200, 1.734B | — | anonymous | 3 | 200, 1.734B ✓ |

**Controle (5d):** cada finding reexecutado 1x via gate (state-changed na tab dona re-armou o guard): 5/5 reproduzem o positivo; controle com `Authorization: Bearer invalid` distingue só /api/Deliverys (500). 4/5 rotas respondem idêntico ao controle → **dados públicos por design** (candidates, não vulnerabilidades confirmadas de acesso).

**Revisão humana simulada (fluxo 04):** 3 aceitos, 2 rejeitados ("dado público já coberto") → feedback retroativo aplicado (score -1, rag-corrections.md). Pendentes: 0. **O humano decide o que segue para correção** (contrato preservado).

## 8. Findings SINTÉTICOS (Run 2): contagem separada

- Runs 2/3 sintéticas: 14 findings em /tmp/opencode/* — **todos marcados synthetic=true no novo schema e excluídos do retrieval real** (filtro default do bridge). Não contam como cobertura real. Nenhum entrou no Turso com confirmed (0a).

## 9. Candidates / blocked / unresolved

- **Candidates (4):** Products, Quantitys, Recycles, Feedbacks — 200 anônimo mas resposta idêntica ao controle → público por design; aguardam decisão humana final (2 já rejeitados na simulação).
- **Confirmed real (1):** /api/Deliverys — 200 anônimo vs 500 com token inválido; anomalia de tratamento de auth (baixo impacto, dados não-sensíveis).
- **Blocked:** BOLA/IDOR entre contas (classes que exigem 2 contas autenticadas navegando basket/feedback entre si) — o RealExecutor atual não mantém sessão de autenticação nos probes; próximas runs precisam de executor autenticado. Complex-B em BB = 0 budget adicional (mantido).
- **Unresolved:** /rest/* surface (só /rest/user/login e /rest/saveLoginIp mapeados); /api/Cards, /api/Complaints, /api/Challenges, /api/Hints, /api/SecurityQuestions/Answers não atingidos dentro do budget.

## 10. Cobertura

- **Estática (WB):** não executada (modo BB declarado). Fonte de rotas: parsing do bundle main.js (14 rotas `/api/*`) — contagem estática = 14 superfícies.
- **Observada (BB):** 8/14 rotas atingidas com HTTP real (57%); 5 públicas (200), 3 protegidas (401); statuses reais registrados.
- **Delta com motivo:** 6 rotas não atingidas — budget esgotado em 22 dispatches pelo repeat guard + saturação K=10; prioridade G1/G2 consumiu iterações em rotas repetidas (guard bloqueou 14). Melhoria declarada: descoberta de rotas antes do loop + executor autenticado.
- **Nada de "100%":** cobertura declarada apenas nestas dimensões, com benchmark (8/14 rotas, 22 dispatches, 5 findings reproduzidos).

## 11. RAG aprende (5e)

- 5 findings reais registrados (origem=agente, pendente_revisao), sanitizados; insert + update_score +1; retrieval na mesma run: query "product catalog API" → 5 resultados score 2.0.
- Fronteira de dados: rag-local.jsonl sem Bearer/cookie/email ([REDACTED] aplicado).
- Sync Turso real: depende do proof envelope do dany-rag (GAP-RAG-1..5); bridge local é a fonte; STATE/ permanece fonte de verdade.

## 12. Bugs do harness encontrados durante tráfego real (esperado)

1. **bb_loop.py rotas default erradas para este lab:** `/api/items`, `/api/orders` (semântica antiga) retornam 500 neste build (`/api/Items` com I maiúsculo existe). Corrigido na run com driver semeando rotas reais do main.js (scripts/run4_real_driver.py:28).
2. **request_log.csv loga status nominal, não real:** `bb_browse_gate.py:93` chama `log_dispatch(..., 200, ...)` no gate time (antes do HTTP) — coluna status é sempre 200 para proceed. Evidência: CSV mostra /api/Addresss e /api/BasketItems como 200, mas o HTTP real retornou 401.
3. **repeat guard por URL é global entre tabs:** `check_url` (bb_tool_guard.py:183) keya por URL sem tab; reprodução precisa de `state-changed` na tab DONA do registro (`tab='loop'`, não a tab da chamada). Documentado no fluxo 5d.
4. **Duas namespaces de tab no loop:** `execute_via_gate` usa tab="loop" (bb_loop.py:114) e RealExecutor usa a própria tab — o guard via URL global mascarou a inconsistência, mas expressions ficam em namespaces diferentes.
5. **`state-changed` só re-arma registros count>1** (bb_tool_guard.py:220): primeira repetição de uma URL vista 1x não é re-armável por state_reset; a 2ª chamada sempre dispara o guard (comportamento conservador, aceitável, mas surpreendente).

## 13. Limitações explícitas

- **O que ainda não é real:** probes autenticados (BOLA entre canary1/canary2), execução browser real (browse_* via plugin em sessão OpenCode — provado no 4d via spawn, mas o loop usa HTTP direto pós-gate), classes B em BB continuam com 0 budget adicional.
- **Depende de humano:** revisão final dos 5 registros (3 aceitos/2 rejeitados na simulação), decisão de correção.
- **Cold start RAG:** hypothesis_from_rag=0 (corpus local vazio no início); após esta run, retrieval retorna 5 padrões reais.
- **Complex-B em BB = 0%** de budget adicional (mantido por decisão fixa).

## 14. Próximo passo DECLARADO

**Run 5 — Executor autenticado + superfície /rest/*:**
1. RealExecutor com sessão de autenticação (login canary1/canary2 → Authorization nos probes), habilitando classes BOLA/IDOR entre contas test-owned.
2. Expandir superfície: rotas /rest/* (saveLoginIp, user/*) + as 6 rotas /api/* não atingidas (Cards, Complaints, Challenges, Hints, SecurityQuestions/Answers).
3. Corrigir bug 2 (status real no request_log: executor reporta status de volta ao log via store-artifact ou coluna nova).
4. Sanitizar e registrar o status real no CSV de request_log antes de novas runs.
5. Provar browse_* real via plugin em sessão OpenCode (dany-gate hook) com o cenário fetch('/main.js') end-to-end.
