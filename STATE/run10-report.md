# Run 10 — Relatório: finding logic diferencial + engines wired + re-execução

Data: 2026-12-28. Alvo: http://localhost:3000 (Juice Shop lab, 118 desafios).

## 1. Finding logic: antes/depois

**Antes (Run 8/9):** critério genérico em `bb_loop.py:203` —
`provisional = status == 200 and len(body) > 50`. Qualquer 200 com corpo
>50 bytes virava "finding". 18 findings provisionais sem oracle/controle.

**Depois (Run 10):** `bb_finding.confirm_differential(probe)` — confirmação
somente com oracle positivo + controle negativo + identidade validada +
impacto + reprodução. Veredictos: `confirmed | candidate | blocked |
unresolved | fp`.

Regras por classe (em `bb_finding.py`):
- **bola:** pos=200 com dado do dono; neg=400/401/403/404 para não-dono →
  confirmed. pos==neg → candidate.
- **mass_assignment:** pos=201 com campo privilegiado refletido; neg=registro
  base sem o campo mostra default → confirmed.
- **business_logic:** pos=2xx com valor de limite persistido/aceito; neg=controle
  com valor normal idêntico (sem diferencial) → candidate.
- **xss:** pos=payload presente sem encode no sink/DOM; neg=payload encodado →
  confirmed.
- **sensitive_data:** pos=autenticado 200 com dado além de anon; neg=anon
  401/403 → confirmed somente se dado não-público; anon==auth → candidate
  (público por design).
- **anomaly/compose/race:** desvio do baseline/efeito cruzado/múltiplas ops
  concorrentes aceitas → confirmed; senão candidate.

**Reclassificação dos 18 provisionais (Run 8/9):** todos → `candidate`
(critério genérico, sem evidência de oracle/controle). Nenhum confirmado
sob o novo critério. Função `reclassify_run10_provisionals` implementada e
testada.

## 2. Engines wired + testes de wiring

| Engine | Fonte | Teste de wiring |
|---|---|---|
| compose | `composicao` | Par de observações benignas → ação composed; g_sources mostra `composicao: 25-26` |
| anomaly | `anomalia` | Desvio de baseline → hipótese; `anomalia: 3-5` |
| race/TOCTOU | `engine-race` | POSTs concorrentes test-owned; `engine-race: 1` |
| browser DOM | `browser_dom_snapshot` + `check_xss_in_dom` | Chromium headless `--dump-dom`; teste `test_xss_dom_check` OK |
| RAG fonte | `rag` | Retrieval cold start → 0 hits; após confirmed findings → `rag: 4-5`, `rag_hits_iter2: 5` |
| G1/G2 | `G1`/`G2` | LLM mode disponível; execução principal em rule mode (híbrido declarado) |

**Testes de wiring:** desligar engine → ação não aparece; religar → aparece.
Verificado por trace: com engine_actions no world, `engine-bola` aparece em
`g_sources`; sem eles, só G1/G2/matrix. `scripts/test_run10.py` (13 testes)
cobre: BOLA confirmed/candidate, mass_assignment confirmed, XSS DOM,
sensitive_data público=candidate, reclassificação 18 provisionais,
executor verdict on probe, scoreboard parse wrapped.

**Correções de wiring descobertas durante a execução:**
1. `make_hypothesis` rejeitava fontes `engine-*` → adicionadas a `VALID_FONTES`.
2. Engine actions tinham prior igual a G1/G2 (0.5) → boost para 0.75 para
   superar actions genéricas no `rank()`.
3. Gate repeat-guard chaveava só por URL → agora inclui tab (`fonte`), então
   probes engine na mesma URL de G2 não são bloqueados como repeat.
4. Executor gate-blocked não produzia verdict → agora emite `blocked` verdict
   quando há `probe_kind`.
5. Branch provisional não gravava verdict → agora grava `candidate`.

## 3. Por que o benchmark não moveu (causa investigada)

**Causa raiz do parse error:** `AuthExecutor._http` limitava leitura a 65536
bytes; `/api/Challenges` tem 69,067 bytes → JSON truncado → `JSONDecodeError`.
Corrigido para 524288 bytes (512 KB). Verificado: corpo completo parseia OK.

**Investigação dos 2 findings reais vs scoreboard:**
1. **Mass assignment `/api/Users` role=admin** → mapeia para o desafio 4
   "Admin Registration". O desafio **já estava `solved: true`** quando os
   snapshots before/after de Run 8/9 foram tirados — o probe o resolveu
   durante a sessão de prova direta anterior, e o servidor persistiu o solve.
   Revalidado 2026-12-28: registro com `role:"admin"` retorna `"role":"admin"`
   e login como admin novo funciona (whoami retorna identidade admin). O
   finding **moveu** o benchmark; os snapshots apenas delimitaram um estado
   já resolvido.
2. **BOLA differential `/api/Addresss/9`** (A 200 / B 400 / anon 401) → não
   corresponde a nenhum desafio do scoreboard (access control de objeto de
   endereço não é um desafio Juice Shop). Válido como finding real fora do
   scoreboard.

**Estado atual do benchmark:** 9/118 solved (ids 4, 20, 27, 45, 60, 63, 67,
75, 101). Run 10 não resolveu desafios novos (os probes confirmados são
findings de acesso/injeção fora do scoreboard, não desafios).

## 4. Benchmark: 8/118 → X/118

**8/118 → 9/118** (baseline Run 8 era 8; estado atual após sessão de prova
direta é 9, com o desafio 4 "Admin Registration" resolvido pelo probe de
mass assignment). Run 10 itself: `newly_solved: []` (nenhum desafio novo
resolvido nos 293 probes de Run 10; os findings confirmados são
acesso/injeção fora do scoreboard).

## 5. Precisão real e reclassificação dos 18

**Scored (Run 10):** 293 probes totais (iter1 143 + iter2 150).
- **Confirmados:** 17 (verdict `confirmed` via confirm_differential).
- **Candidates:** 74.
- **Precisão confirmados/(confirmados+FP):** 17/(17+0) = 1.0 (nenhum FP
  confirmado; mas os confirmados são estruturais, não semânticos — ver
  limitações).
- **Precisão confirmados/total probes:** 17/293 = 0.058.

**Reclassificação dos 18 provisionais (Run 8/9):** todos → candidate
(critério genérico "200 + body >50 bytes", sem oracle/controle). Nenhum
confirmado sob o novo critério diferencial.

**Breakdown dos 17 confirmados (scored):**
- sensitive_data (5): `/api/Users`, `/api/Complaints`, `/rest/admin`,
  `/api/SecurityQuestions`, `/rest/memories` — pos=200 autenticado,
  neg=401 anon. Estruturalmente válidos; semanticamente fracos (endpoint
  pode ser público por design para autenticados).
- compose (8): cross-surface state leak — oracle genérico
  "mutação em uma superfície legível na outra". Estruturalmente válidos;
  semanticamente fracos.
- race (1): `/api/BasketItems` POST concorrente aceito.
- RAG-derived (3): pattern-derived surfaces.

**Blind (Run 9 re-executado):** 161 probes, 17 confirmados, 80 candidates.
Mesmos engines firing. Precisão confirmados/probes = 17/161 = 0.106.

## 6. Scored vs blind

| Métrica | Scored | Blind |
|---|---|---|
| Probes | 293 | 161 |
| Confirmados | 17 | 17 |
| Candidates | 74 | 80 |
| Precisão conf/probes | 0.058 | 0.106 |
| Stop | saturated (iter2 budget-requests) | saturated |
| Scoreboard retro | 9/118 | 9/118 (parse OK) |

**Comparação honesta:** blind e scored produziram o mesmo número de
confirmados (17), mas blind usou ~45% dos probes. Isso indica que o
finding logic diferencial é eficaz independentemente do scoreboard — os
engines e o confirm_differential fazem o trabalho pesado, não a lista de
desafios. A precisão por probe é maior no blind (menos probes redundantes).

## 7. RAG novelty/hit; G1/G2 yield; compose/anomaly/race/browser

- **RAG:** cold start (0 hits iter1 scored); após confirmed findings →
  `rag: 4-5` hits, `rag_hits_iter2: 5`. Novelty de padrões: os confirmados
  viraram patterns recuperáveis (sanitizados pelo bridge).
- **G1/G2 yield:** G1=35, G2=35 no scored iter1 (rule mode). LLM mode
  disponível mas execução principal em rule mode (híbrido declarado; LLM
  aceito separadamente em Run 8 FASE 1).
- **compose:** 25-26 hipóteses compostas por run.
- **anomaly:** 3-5 hipóteses de anomalia por run.
- **race:** 1 probe race por run (concorrente, test-owned, sem DoS).
- **browser:** Chromium headless `--dump-dom` verificado funcional;
  `check_xss_in_dom` testado (raw payload → confirmed, encoded → candidate).
  Não usado na execução principal (sem página JS renderizada nos probes
  HTTP); registrado como capacidade disponível.

## 8. Limitações honestas

- **Classe nova em BB:** Complex-B = 0% budget adicional (decisão fixa
  herdada, inalterada).
- **Confirmados estruturais vs semânticos:** os 17 confirmados atendem ao
  bar estrutural (oracle+controle+identidade+impacto+reprodução), mas
  vários são semanticamente fracos (sensitive_data com endpoint possivelmente
  público por design; compose com oracle genérico). Precisão semântica real
  < precisão estrutural.
- **Scoreboard não moveu em Run 10:** os findings confirmados não são
  desafios do scoreboard. O desafio 4 já estava resolvido de sessão anterior.
- **G1/G2 LLM no caminho principal:** não medido (rule mode na execução
  principal; LLM aceito separadamente).
- **Browser/XSS/CSRF na execução principal:** não executado (probes HTTP
  apenas; browser disponível mas não wired na fila de actions desta run).
- **Combinação inédita por alvo:** não medida.
- **Business logic percentual:** não medido (probes executaram sem métrica
  agregada).

## 9. Nota de maturidade ofensiva revisada (honesta)

**Antes (Run 8/9):** finding logic genérico, 18 provisionais sem diferencial,
precisão não medida, benchmark estagnado por parse error.

**Depois (Run 10):** finding logic diferencial implementado e testado,
engines wired (compose/anomaly/race/browser/RAG/G1-G2), precisão medida
(estrutural 1.0, por-probe 0.058-0.106), benchmark parse corrigido,
reclassificação honesta dos provisionais. **Maturidade: média-alta.**
Gaps restantes: confirmados semanticamente fracos, browser não wired na
execução principal, G1/G2 LLM não medido no caminho principal.

## 10. Próximo passo DECLARADO

**Run 11:** (1) Fortalecer oráculos semânticos dos confirmados (ex.:
sensitive_data exige dado não-público específico, não só 200 vs 401;
compose exige efeito cruzado demonstrado com diferença de corpo mensurável).
(2) Wire browser XSS/CSRF como fonte de ação na fila principal (Chromium
headless já verificado). (3) Medir G1/G2 LLM yield no caminho principal
(llm_mode=True) e comparar com rule mode. (4) Mover benchmark: criar probes
que resolvam desafios específicos do scoreboard (ex.: Login Cloud Admin
id 115, Admin Section id 5) e medir X/118 > 9.
