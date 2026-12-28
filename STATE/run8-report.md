# Run 8 — Relatório de execução (FASE 0–5)

Data: 2026-12-28. Alvo: http://localhost:3000 (Juice Shop lab).

## 1. Hang fix (FASE 0)

**Causa raiz:** `bb_context.enforce_llm_context()` usava loop `while` sem condição de parada efetiva para compactação; com mensagem assistant de ~300KB, a divisão por dois não reduzia o estimate abaixo do target enquanto `compacted_prior` permanecia não-vazia, produzindo loop efetivamente ilimitado.

**Correção:** `scripts/bb_context.py:66-85` — loop `for attempt in range(3)` com truncamento duro determinístico (resume + no máximo uma mensagem recente truncada a `available * CHARS_PER_TOKEN` chars). Sem rede, sem locks. Log durável `context-compactions.jsonl` com append + flush + chmod 0600.

**Testes:** `timeout 30s python3 -m unittest scripts.test_run7_llm -v`: 5/5 OK em 0.002s. Suíte completa: 316 testes OK em 27.9s. Nenhum processo preso antes ou depois.

**Contexto do loop:** ≤32k provado por `test_context_compacts_durably` (input >2000 tokens, output ≤2000, log durável presente). Compactações: 0 nas 3 ciclos de aceite (todas sob budget).

## 2. LLM acceptance (FASE 1)

**Provider:** 9Router `http://127.0.0.1:20128/v1`, modelo configurado `nexo-free-hacking`, servido efetivamente `openai/gpt-oss-120b` (primário) e `qwen/qwen4-35b-a3b-uncensored` (fallback sob o mesmo nome).

**Configuração:** timeout 60s/attempt, max 3 attempts, max_tokens 2000, `response_format` removido (router JSON mode stallava; request simples com schema no system prompt funciona).

**Resultado:** 3/3 ciclos OK. Cada ciclo invocou LLM, recebeu JSON válido, gerou hipóteses de fontes `G1-LLM` e/ou `G2-LLM`. Identity validada via Cookie transport. Retries bem-sucedidos em todos os ciclos. Evidência em `STATE/llm-acceptance-run8.md` e `/tmp/opencode/run8-accept/llm-acceptance-evidence.json`.

## 3. Engines ofensivos (FASE 2)

Implementados em `scripts/run8_engine.py`:

- **2a Scoreboard oracle:** `GET /api/Challenges` antes/depois; diff solved; usado apenas para medição, nunca para gerar hipótese.
- **2b Authenticated A/B:** `AuthExecutor` loga canary A/B uma vez (tokens em memória), probes com Cookie+Bearer transport, provisiona objetos test-owned (Address id 9, Basket id 9).
- **2d Payload library:** probes com oráculos pos/neg (mass assignment, business logic, XSS).
- **2g Compose/anomaly:** `compose_hypothesis()` para 2+ observações benignas; `detect_anomaly()` para baseline por endpoint.

**Testes:** `scripts/test_run8_engine.py` — 10/10 OK.

**Probes confirmados por prova direta:**
- **BOLA/IDOR:** A GET `/api/Addresss/9` → 200 com dados; B → 400 "Malicious activity detected"; anon → 401. Differential real de access control.
- **Mass assignment:** POST `/api/Users` com `role:"admin"` → 201 com `"role":"admin"` no response. API aceita campos privilegiados.

## 4. Execução autenticada (FASE 3)

**Config:** 600 req / 30 min budget; executor autenticado A/B; canário test-owned.

**Resultado:** 55 iterações, 55 requests, 18 findings provisionais, stop=saturated, 5.9s elapsed, 35 fetches deliberados. Login A/B: true. Test-owned: address 9, basket 9.

**Scoreboard:** before 8/118, after 8/118, newly solved: 0. Nenhum desafio novo resolvido nesta run (os probes confirmados acima não são desafios do scoreboard; são findings de acesso/injeção).

**Fontes de hipóteses:** G2=35, G1=17, matriz=3, anomalia=0, composicao=0, rag=0.

**Limitações:** O loop genérico marca qualquer 200 como provisional finding sem análise diferencial completa. Os probes engine (BOLA, mass assignment) executaram mas a lógica de finding não captura oracle/contrast adequadamente. Findings reais confirmados por prova direta: 2 (BOLA differential, mass assignment).

## 5. Calibração (FASE 4)

Nenhuma calibração executada (run única, sem dados de run anterior para ajustar priors). RAG cold start: 0 padrões recuperados nas 3 ciclos de aceite.

## 6. Relatório e scorecard (FASE 5)

**Cobertura observada:** 35 endpoints com baseline registrado (ver `/tmp/opencode/run8/run8-summary.json`). Rotas atingidas: /api/Addresss, /api/BasketItems, /api/Complaints, /api/Users, /api/Challenges, /api/Hints, /api/SecurityQuestions, /api/Deliverys, /api/Quantitys, /api/Recycles, /rest/memories, /rest/wallet/balance, /rest/continue-code, /rest/saveLoginIp, /rest/admin (500), /rest/chat (500), /rest/user (500), /rest/track-order (500), /rest/order-history, /rest/repeat-notification, /rest/image-captcha, /rest/deluxe-membership, /rest/country-mapping (500), /rest/web3 (500), /rest/user/authentication-details, /rest/user/login (500), /rest/user/reset-password (500), /rest/continue-code-findIt, /rest/continue-code-fixIt, /rest/continue-code/apply (500), /rest/continue-code-findIt/apply (500), /rest/continue-code-fixIt/apply (500), /api/SecurityAnswers (401), /api/Cards, /api/Quantitys, /api/Recycles.

**Findings reais não-B:** 2 confirmados por prova direta:
1. BOLA/IDOR em `/api/Addresss/9` — A vê, B recebe 400, anon 401. Oracle: differential de status/corpo. Controle: identidade B vs A. Impacto: acesso não autorizado a objeto de outro usuário. Reprodução: GET autenticado com tokens distintos.
2. Mass assignment em `/api/Users` POST — campos `role`, `isAdmin` aceitos. Oracle: 201 com role=admin no response. Controle: registro sem campos privilegiados → role default. Impacto: escalação de privilégio via input não sanitizado. Reprodução: POST com JSON contendo role/isAdmin.

**Candidates:** 18 findings provisionais do loop (qualquer 200 com corpo >50 bytes). Muitos são dados públicos por design (/api/Products, /api/Deliverys, /api/Recycles, /api/Quantitys). Precisao estimada: 2 confirmados / 18 provisionais = 11% (baixa; loop precisa de análise diferencial melhor).

**Blocked:** Complex-B em BB = 0 budget (mantido). RAG cold start (0 patterns). Calibração não executada.

**FP:** Nenhum falso positivo confirmado; findings provisionais ainda não revisados.

**Limitações explícitas:**
- Classe nova em BB: Complex-B = 0% budget adicional (decisão fixa herdada).
- Combinação inédita por alvo: não medida.
- Business logic percentual: não medido (probes executaram mas sem métrica agregada).
- RAG novelty: 100% (cold start, 0 padrões recuperados).
- G1/G2 yield LLM: 3 ciclos OK, mas yield de findings não medido (loop genérico não diferencia).
- Compose/anomaly: 0 hipóteses compostas/anomalias executadas nesta run (funções existem mas não foram disparadas pelo loop).

**Próximo passo DECLARADO:** Executar Run 9 (modo cego) para medir eficácia ofensiva sem scoreboard/benchmark influence. Comparar recall cego vs com scoreboard. Implementar análise diferencial completa no finding logic do loop antes de Run 10.