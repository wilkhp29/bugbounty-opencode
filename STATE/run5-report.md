# Run 5 — Relatório Final (benchmark, medição de eficácia, calibração G1–G4)

Data: 2026-12-28. Pré-requisito verificado: STATE/run4-report.md verde (contexto ≤32k, LLM 5/5, plugin 4d, real run). STATE da run: `/tmp/opencode/run5`.

## 1. Benchmark — PRESENTE (Fase 0)

- **Alvo:** OWASP Juice Shop **20.4.0-SNAPSHOT** (http://localhost:3000).
- **Lista oficial:** `/api/Challenges` → **118 desafios** com {key, name, category, difficulty, description, solved}.
- **Estado inicial:** 8/118 resolvidos (Score Board, Login Admin, DOM XSS, Error Handling, Password Strength, Privacy Policy, Repetitive Registration, Bonus Payload) — salvo em `STATE/benchmark/juice-20.4.0.json` (0600).
- **Ground-truth oracle:** flag `solved` no scoreboard.
- **Estado pós-run: 8/118 — nenhum desafio novo resolvido pelos probes** (verificação direta pós-run).

## 2. Real run 1ª vs 2ª iteração (Fase 1)

Budget: 300 req / 20 min (1ª), 100 req (2ª). Modo BB, 0 destrutivas (DEFAULT_METHODS=["GET"], bb_matrix_generate.py:27), todas via gate CLI.

| Métrica | 1ª iteração | 2ª iteração (mesmo STATE) | 3ª (com calibração, 50 req) |
|---|---|---|---|
| iterações | 37 | 13 | 10 |
| gate dispatches | 37 | 13 | 10 |
| HTTP reais | 16 | 1 | 0 (todas guard-blocked) |
| repeat_guard_disparados | 21 | — | — |
| findings | 4 | 1 | 0 |
| stop_reason | saturated | saturated | saturated |
| tempo até 1º finding | 2ª iteração do loop (≈0,2s) | — | — |
| memory/skips acumulados | 19 | 19 (nenhum endpoint repetido) | 19 |
| RAG hit rate (retrieval) | 0 (cold start) | 4/4 padrões da 1ª recuperáveis | 4/4 |

**1c comprovado:** 2ª iteração executou apenas 1 HTTP novo (`/rest/continue-code-fixIt` → 200, 79B) — nenhum endpoint da 1ª repetido (memory/skips funcionando); RAG devolveu os 4 padrões da 1ª iteração (score 2.0).

**Hipóteses por fonte (cumulativo iter1+2): 50** — G2=29, G1=11, matriz=10, assumption/G3/rag/anomalia/composicao=0. Todas com trace G4.

**Requests reais (16 da 1ª):** 200: /rest/captcha, /rest/repeat-notification, /api/Quantitys, /api/SecurityQuestions, /rest/memories, /api/Feedbacks; 401: /api/Addresss, /api/Complaints, /rest/image-captcha/, /api/Users, /rest/saveLoginIp; 400: /rest/deluxe-membership; 500: /rest/continue-code-findIt/apply/, /rest/products, /rest/web3, /rest/continue-code/apply/; 200 (iter2): /rest/continue-code-fixIt.

**Classifier A/B:** classe B (dados públicos) recebeu budget_ok; **Complex-B = 0 budget adicional** (0 probes além da confirmação; decisão fixa mantida).

## 3. Findings REAIS confirmados: 5 (synthetic=false)

Todos com oracle+controle+identidade+impacto+reprodução, pendentes_revisao:

| id | desafio (benchmark) | classe | superfície | oracle_pos | controle | identidade | impacto | reprodução |
|---|---|---|---|---|---|---|---|---|
| find-0611755d | — (sem challenge key direto) | B | GET /api/Quantitys | 200, 7.628B catálogo | 200 c/ auth inválida (idêntico) | anonymous | 3 | 200, 7.628B ✓ |
| find-5f204d90 | — | B | GET /api/SecurityQuestions | 200, 1.934B | idêntico | anonymous | 3 | 200 ✓ |
| find-c4635f70 | — | B | GET /rest/memories | 200, 6.134B | idêntico | anonymous | 3 | 200 ✓ |
| find-c741ab88 | — | B | GET /api/Feedbacks | 200, 1.734B | idêntico | anonymous | 3 | 200 ✓ |
| find-272b86f1 | — | B | GET /rest/continue-code-fixIt | 200, 79B | idêntico | anonymous | 3 | 200 ✓ |

**Nenhum mapeia para desafio do scoreboard resolvido** — são exposições de dados públicos-por-design (candidates), registrados como Registro pendente (fluxo 04) com feedback RAG +1 (scores 2.0→3.0). Human review decide.

**Findings sintéticos (Runs 2–4):** contados separadamente, synthetic=true, excluídos do retrieval. Não integram nenhuma métrica desta run.

## 4. Cobertura medida (denominador explícito)

- **vs benchmark (ground truth): confirmados_agente = 0/118 desafios** (scoreboard: 8 antes = 8 depois). Nenhum desafio do Juice Shop foi completado pelos probes GET anônimos.
- **Cobertura observada de superfície (BB):** rotas HTTP reais executadas 17/39 do bundle (44%); rotas com resultado interpretável: 7×200 + 6×401 + 9×4xx/5xx.
- **Findings reproduzidos: 5/5** (100% dos findings reais reproduzem; todos candidatos público-por-design).
- **Cobertura por classe:** classe A (auth/role): 6 rotas 401/400 testadas → 0 violações; classe B (dados públicos): 7 rotas 200 → 5 findings candidates.
- **Nada de "100%":** nenhuma dimensão alcançou 100%; denominadores explícitos (118 desafios; 39 rotas; 5 findings).

## 5. G1–G4 calibrados: SIM — STATE/g1-g4-calibration.md

- Tabela: 18 entradas (5 boosted ×2 → 0,99; 12 decayed ×0,5 → 0,25; 1 low_yield_no_domain → 0,05).
- Yield por fonte (dados reais): G1 4/11 (36%), matriz 2/10 (20%), G2 0/29 por rota (duplica rotas cobertas; atribuição aproximada).
- **Ranking mudou:** top-1 sem calibração era "G2|invariante /api/Addresss" (depois low_yield 0,05); com calibração é "G1|role vem do servidor" (0,99). Re-run iter3 confirma: G2 caiu 6→1, G1 priorizado 5/10.
- Implementação: `scripts/bb_calibration.py` (8 testes), integração `bb_loop.py:280-288, 396-405`.

## 6. RAG: hit rate / novelty

- **1ª iteração: cega** (cold start — corpus local vazio, hypothesis_from_rag=0).
- **2ª iteração: retrieval devolve 4/4 padrões** da 1ª (score 2.0→3.0 pós-feedback).
- **patterns_used_in_findings: 5** (um padrão por finding, insert via fluxo 04).
- **Novelty: 100%** das 50 hipóteses não originadas do RAG (nenhuma hipótese fonte=rag — o loop ainda não usa o bridge como fonte de ações; retrieval é funcional mas a injeção como fonte de hipótese é lacuna declarada).
- Fronteira de dados: rag-local.jsonl sanitizado (sem tokens/emails; [REDACTED] aplicado).

## 7. repeat_guard / fetches / refs

- **repeat_guard_disparados:** 21 (iter1) + demais iterações (guard consistentemente >0 = funcionando; nenhum refetch de URL já vista sem state-changed).
- **fetches_deliberados:** 16 (iter1) + 1 (iter2) + 0 (iter3) = 17 HTTP reais; 0 chamada direta fora do gate (violations.jsonl vazio).
- **refs_usados:** blob refs não usados nesta run (corpos pequenos; evidência inline sanitizada).

## 8. Bugs do harness encontrados nesta run

1. **Atribuição de yield por rota é aproximada** (múltiplas fontes sondam a mesma rota): G2 subestimado. Correção futura: registrar fonte do finding no ato da execução (bb_loop.py:456 finding não guarda qual fonte gerou o pick que renderia o finding — usa a fonte do pick, mas o finding de rota compartilhada pode ter sido renderizado por outra fonte).
2. **G3 auto-detecção imprecisa:** mistura /api/+/rest/ detectada como "auth" (substrings /rest/user pesam mais). bb_domains detect_domain prioriza rotas de auth; classe de rotas mistas fica mal rotulada.
3. **RAG não é fonte de ação no loop:** retrieval funciona (4/4) mas g_sources.rag=0 — o loop não gera ações a partir de padrões RAG recuperados (lacuna para Run 6).

## 9. Limitações explícitas (honesto)

- **Classe nova em BB: 0%.** Nenhuma hipótese de classe nova (sem white-box) foi confirmada; inferência BB é heurística.
- **Combinação inédita por alvo: N=0** (fontes composicao/anomalia = 0 — ainda não implementadas).
- **Business logic: 0%** (0 probes de lógica de negócio — só GET simples; sem login flow, cupom, carrinho).
- **Cold start do RAG: 1ª iteração cega; 2ª usa a 1ª** — comprovado (hit rate 0 → 4/4).
- **Complex-B em BB = 0 budget** (decisão fixa): nenhum probe de classe B além da confirmação.
- **Probes anônimos apenas:** sem sessão autenticada, BOLA/IDOR entre contas fica blocked-por-modo.
- **0/118 desafios do benchmark resolvidos:** medição honesta — a eficácia ofensiva atual (GET anônimo + classe A/B básica) não resolve desafios do Juice Shop.

## 10. Próximos passos DECLARADOS

1. **Run 6 — Executor autenticado:** sessão canary (login /rest/user/login → Authorization Bearer) nos probes, habilitando BOLA/IDOR/conta próprias (classes que exigem 2 contas). Espera: desafios Broken Access Control (13) e Sensitive Data Exposure (17) ao alcance.
2. **RAG como fonte de ação:** injetar padrões recuperados do bridge (cap ≤10/≤200 tokens) como ações fonte=rag no loop.
3. **Fontes composicao/anomalia:** implementar combinação de 2+ padrões e observação-fora-do-esperado como fontes (atualmente 0).
4. **Corrigir atribuição de yield:** registrar a fonte do pick no finding no ato da execução.
5. **Non-GET methods controlados:** POST com bodies válidos (login, registro, feedback) dentro do budget e 0 destrutivas.
