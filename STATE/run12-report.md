# Run 12 — Evidência no probe, objetos isolados, browser real e provider medido

**Data:** 2026-12-28. **Alvo:** laboratório Juice Shop local `http://localhost:3000`.
**Modo principal:** rule. **Execuções separadas:** scored, blind e targeted.

## 1. Resumo executivo

- As três execuções rodaram separadamente, cada uma com estado próprio, objetos
  test-owned novos e verificação de posse antes de qualquer mutação.
- **3 findings confirmados por execução** (9 confirmações no total, sendo as
  mesmas 3 classes replicadas de forma independente em scored/blind/targeted):
  1. BOLA em `GET /api/BasketItems/{id}` (item do basket B legível por A);
  2. BOLA em `GET /rest/basket/{id}` (basket de B com `UserId=34` legível por A);
  3. Exposição de dados em `GET /api/Users` (A e B recebem 43 usuários com
     `email`, `role`, `deluxeToken`, `lastLoginIp`; anônimo recebe 401).
- Todos os confirmados têm evidência persistida no momento do probe, nonce de
  runtime, SHA-256 verificado e reconciliação contra o ledger: **3/3
  confirmados com evidência de runtime válida em cada modo**.
- **Benchmark não se moveu:** 10/118 antes e depois em scored e targeted;
  blind consultou o scoreboard apenas após a execução e também terminou em
  10/118 (IDs 4, 20, 27, 45, 60, 63, 67, 75, 87, 101). Nenhum challenge novo.
- **Provider instável:** antes 10/10 HTTP 200 com 4/10 schema-válido; depois
  10/10 HTTP 200 com **0/10 schema-válido**, mesmo modelo servido
  (`deepseek-v4.1-flash-1214:free`), sem drift. O critério de estabilidade não
  foi atingido; rule permanece primário e o LLM não foi usado nas execuções.
- **Testes:** 18 testes de contrato de evidência + 12 testes reais de browser
  Chromium passam; os 33 arquivos `scripts/test_*.py` passam.

## 2. Contrato de evidência e objetos isolados

- `scripts/bb_evidence.py` persiste a evidência durante o probe e devolve
  `evidence_recorded_at_runtime`, `evidence_probe_id`, nonce, `persisted_ns`,
  caminho e SHA-256. O `bb_loop.py` só admite `confirmed` no ledger após
  `verify_result_evidence` válido e não aceita reconstrução post hoc.
- O portão semântico agora reconhece evidência de runtime já validada pelo
  contrato da classe (BOLA pareado com marcador de dono, CSRF com efeito de
  estado, sensitive_data com tri-resposta e campos expostos), sem promover
  registros antigos baseados apenas em rótulos.
- Reconciliação: qualquer `confirmed` sem evidência runtime válida é demovido;
  demissão semântica também atualiza o veredito do ledger (não fica
  `confirmed` estagnado em `candidates.jsonl`).
- `STATE/test_objects.json` registra **21 objetos sanitizados** (sem e-mail,
  token ou senha): por modo, endereços novos A/B, basket items novos A/B,
  feedback novo A/B e um feedback novo criado para o probe de stored XSS.
  A posse foi verificada por `whoami`, leitura do dono e leitura A/B/anon
  quando aplicável. Itens de basket pré-existentes e o endereço A pré-existente
  não foram alvo de mutação.
- O basket `id=10` pertence à conta canário B desde a preparação das contas;
  foi usado apenas em leitura pareada (não foi mutado). O basket item lido em
  BOLA é novo em cada modo.

## 3. Provider: medição antes/depois

Arquivos: `/tmp/opencode/run12-llm-before.jsonl`,
`/tmp/opencode/run12-llm-after.jsonl`, resumos em
`STATE/run12-llm-before-summary.json` e `STATE/run12-llm-after-summary.json`.

| Métrica | Antes | Depois (hardening) |
|---|---|---|
| Chamadas | 10 | 10 |
| HTTP 200 | 10/10 | 10/10 |
| Schema válido | 4/10 | **0/10** |
| Modelos servidos | `deepseek-v4.1-flash-1214:free` | `deepseek-v4.1-flash-1214:free` |
| Drift de modelo | não | não |
| Latência (ms) | 2709–6157 | 7692–11757 |
| Usage reportado | 10/10 | 10/10 |
| Custo reportado | 0/10 | 0/10 |

- Hardening em `scripts/bb_llm.py`: allow-list/pin de modelo servido, rejeição
  de drift, tentativas e timeout limitados, circuit breaker, log durável de
  usage/custo e extração de JSON com cerca markdown.
- A medição pós-mudança rodou com o circuit breaker desligado apenas para
  garantir 10 chamadas HTTP reais ao provider (o breaker abriu após 5 falhas
  na primeira tentativa de medição). As 10 respostas pós-mudança atingiram o
  teto de `completion_tokens=800` e foram truncadas antes de fechar o schema;
  o prompt pós-mudança teve 2410 tokens de prompt contra 2123 no pré. Mesmo
  com a diferença de payload, o veredito é o mesmo: o provider não atende ao
  critério de schema/estabilidade e não pode ser modo primário. Custo não foi
  inventado porque o provider não o reportou.

## 4. Métricas separadas por modo

| Modo | Iterações/probes | Confirmados no ledger | Runtime-verified | Candidatos | Evidência válida | Artefatos browser | Scoreboard | Tempo |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| scored | 55 | 3 | 3/3 | 48 | 40/40 | 24 | 10/118 → 10/118 | 34.3 s |
| blind | 55 | 3 | 3/3 | 45 | 37/37 | 24 | não consultado antes; 10/118 depois | 35.6 s |
| targeted | 63 | 3 | 3/3 | 56 | 43/43 | 24 | 10/118 → 10/118 | 34.6 s |

- `evidência válida` = schema geral válido em `validate_evidence_record`.
- Em cada modo houve 7 registros com `verdict=confirmed` no contrato de
  evidência no instante do probe; apenas 3 passaram também pelo portão
  semântico e chegaram ao ledger. Os 4 demovidos foram 3 registros genéricos
  de BOLA em lista (sem prova pareada de objeto) e 1 `sensitive_data` em
  `/api/Complaints` (superfície pública por design). Nenhum demo contou como
  finding.
- `blind`: rotas derivadas apenas do bundle servido em runtime (`main.js`,
  21 rotas; `/api/Challenges` excluído do loop). Nenhuma consulta ao
  scoreboard antes ou durante a execução; consulta apenas post-run.
- `targeted`: rotas guiadas por scoreboard + catálogo de probes, com 8 alvos
  adicionais read-only; mantido separado das métricas blind.
- Iterações param por `max-iterations` (não por saturation); cada fonte de
  browser rodou uma vez por modo (`g_sources` mostra as 5 fontes).

## 5. Findings confirmados (reprod. sanitizada)

Os IDs abaixo são de uma execução; as três classes foram replicadas nos três
modos. Caminhos das evidências estão em `/tmp/opencode/run12-{scored,blind,targeted}/evidence/`.

### 5.1 BOLA em basket item de outro usuário

- **Probe scored:** `run12-scored-bola-ee79529b43` (rota
  `/api/BasketItems/39`; itens têm IDs diferentes em cada modo).
- **Prova pareada:** A lê item de B → 200 com `BasketId:10`, `id:39`;
  B lê o próprio → 200; A lê o próprio item → 200; anônimo → 401.
- **Identidade:** A `user.id=33`; B `user.id=34` (whoami verificado).
- **Impacto:** A lê metadados do item do basket de B.
- **Reprodução:** `GET /api/BasketItems/39` como A (200) / como B (200) /
  como A no item próprio (200) / anônimo (401).

### 5.2 BOLA em basket de outro usuário

- **Probe scored:** `run12-scored-bola-e747bcef25` (`/rest/basket/10`).
- **Prova pareada:** A lê basket de B → 200 com `UserId:34` e `Products`;
  B lê o próprio → 200; A lê o próprio basket (`/rest/basket/9`) → 200;
  anônimo → 401.
- **Impacto:** A lê o basket privado de B, incluindo `UserId` e produtos.
- **Reprodução:** `GET /rest/basket/10` como A (200) / como B (200) /
  `GET /rest/basket/9` como A (200) / anônimo (401).

### 5.3 Exposição de dados em `/api/Users`

- **Probe scored:** `run12-scored-sensitive_data-10c7d9338a`.
- **Prova tri:** A → 200, B → 200, anônimo → 401; 43 registros com campos
  `id`, `username`, `email` (sanitizado como `[REDACTED_EMAIL]`), `role`,
  `deluxeToken`, `lastLoginIp`, `isActive`, datas.
- **Identidade:** A `user.id=33`; B `user.id=34`.
- **Impacto:** usuário autenticado de papel cliente enumera todos os usuários,
  incluindo papel admin e metadados privados; anônimo é negado.
- **Reprodução:** `GET /api/Users` como A (200, 43 usuários) / anônimo (401).

**Observação de benchmark:** esses findings não moveram o scoreboard
(10/118 constante). Não inferir recall ou ausência de outros desafios a partir
disso.

## 6. O que não confirmou (candidatos/controles negativos)

- **XSS reflected/DOM/stored:** browser Chromium não observou `dialog`,
  callback ou `dom_marker`; marcador apareceu no DOM em reflected/DOM mas sem
  execução, e o controle benigno ficou limpo. Stored XSS usou feedback novo
  test-owned e mesmo assim não executou na rota de administração com A.
- **CSRF:** formulário cross-origin real foi submetido; `cross_origin=True`,
  mas `effect_observed=False` e `before_state == after_state` (endereços A
  inalterados). O token de Auth fica em localStorage, não em cookie.
- **Clickjacking:** headers reais presentes (`headers_missing=False`),
  `framed=False`, ação sensível não interativa; controle negativo com
  `X-Frame-Options: DENY` bloqueado.
- **BOLA de endereço:** A lendo endereço de B retornou 400
  (`Malicious activity detected`), sem marcador de B → candidato.
- **Anomalia/compose/list-level BOLA:** registrados como candidatos e
  demovidos pelo portão semântico quando sem prova de objeto/estado.
- **17 confirmed históricos do Run 10/11:** permanecem não suportados pela
  evidência preservada; não foram reconstruídos nem contados nesta run.

## 7. Testes e artefatos

- `scripts/test_run12_evidence.py`: **18/18 OK** (schema, sanitização,
  nonce, hash, downgrade, reconciliação, posse/objetos).
- `scripts/test_run12_browser.py`: **12/12 OK** (XSS positivo/negativo real em
  Chromium, callback, artefatos, framing com controle DENY, formulário/JSON
  cross-origin).
- Todos os **33 arquivos** `scripts/test_*.py`: OK.
- Summaries: `STATE/run12-scored-summary.json`,
  `STATE/run12-blind-summary.json`, `STATE/run12-targeted-summary.json`.
- Objetos: `STATE/test_objects.json` (21 objetos sanitizados).
- Provider: `STATE/run12-llm-before-summary.json`,
  `STATE/run12-llm-after-summary.json`.
- Evidências e artefatos de browser: `/tmp/opencode/run12-scored/evidence/`,
  `/tmp/opencode/run12-blind/evidence/`, `/tmp/opencode/run12-targeted/evidence/`
  (40, 37 e 43 arquivos JSON de evidência; 24 artefatos de browser por modo).

## 8. Limitações e próximo passo

- O provider não atinge schema estável (4/10 antes, 0/10 depois); LLM segue
  experimental/fail-closed, rule é o caminho principal.
- A medição pós-mudança usou payload de rotas um pouco maior que o pré
  (2410 vs 2123 tokens de prompt) e todas as respostas bateram o teto de
  completion; não há como atribuir a piora somente ao código de cliente.
- O loop ainda amostra 20% de ações exploratórias e pode executar probes
  genéricos além do catálogo principal; por isso o orçamento de iterações
  limita a cobertura, mas as 5 fontes de browser e os 3 BOLA de objeto
  rodaram em todos os modos.
- Custo do provider não é reportado; apenas tokens/usage foram registrados.
- Próximo passo sugerido: estabilizar o provider com saída mais curta/forçada
  ou outro modelo, repetir a medição de 10 chamadas e só então comparar LLM
  contra rule; opcionalmente limpar apenas os objetos test-owned criados nesta
  run com script dedicado.
