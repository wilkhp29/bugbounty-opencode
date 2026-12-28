# Run 15 — relatório

Data: 2026-12-28. Escopo: `http://localhost:3000` (Juice Shop local). Estado parcial; execução targeted limitada, não cobertura completa.

## Path check e inventário

PWD==PROJECT_ROOT; hash de `STATE/run12-report.md` `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`; `STATE/path-check.md`. Lidos relatório Run 14, identities, scoreboard prévio e SCOPE. `run8_engine.py` contém credenciais fixas antigas, `STATE=/tmp/opencode/run8` e main que cria/loga contas e fixtures; não reutilizado. Decisão no plano `STATE/run15-plan.md`.

## Session helper e wiring

Criados `scripts/bb_session.py`, `scripts/run15_targeted.py` e `scripts/test_bb_session.py`. 9/9 testes unitários passaram: roundtrip create/login/whoami (stubbed), ausência de token em arquivo identities, Cookie transport, ownership read, request recording, EvidenceRecorder no ato, bypass import, mismatch de identidade e limpeza de secrets. O runner efetivamente importa/instancia Session e o chama no main; `STATE/session-wiring.md` registra wiring e limites do bypass. Gate browse não aplicável: sem browse dispatch. Secrets das contas Run 15 residiram em memória do processo do runner e foram limpos em finally; `STATE/run15-identities.json` tem aliases/IDs apenas.

## Targeted / benchmark

20 requests serializadas em aproximadamente 0.24 s. Duas contas test-owned A/B, IDs 53/54; item de basket novo de B ID 47. BOLA pareado: A lê item B (200), B próprio (200), A próprio (200), anon (401). Um finding novo confirmado na execução: leitura cross-account de item sintético, impacto restrito ao canário. Evidence: `STATE/evidence/run15-bola-basket-item-cross-account.json`, SHA-256 `78ea8adce80b61538432bb2f747946c320a08ee6617b3b81898e8933f855fac2`, contract `confirmed_ok=true`. Reprodução: `GET /api/BasketItems/47` como A 200; como dono B 200; A no item próprio 200; anônimo 401.

Scoreboard 10/118→10/118; novos challenges: nenhum. `View Basket` ID 87 já solved; sem afirmar que esse probe acionou o challenge. Ver `STATE/targeted-run15.md` e snapshots before/after.

Probe inicial de implementação com BasketId nulo foi descartado como evidência insuficiente. O segundo runner corrigiu a associação ao bid test-owned, e somente a evidência corrigida foi retida para o finding.

Não rodados: SQLi, admin role/mass assignment, reset, business logic, XSS, CSRF/clickjacking. Nenhum resultado negativo inferido para essas classes; faltam contratos específicos e budget/revisão para prosseguir sem ambiguidade.

## Scored, Blind e Targeted — separados

- Run 12 scored: 55 iterações, 3 confirmados com evidência; 10/118→10/118.
- Run 12 blind: 55 iterações, 3 confirmados com evidência; 10/118 pós-run.
- Run 12 targeted: 63 iterações, 3 confirmados com evidência; 10/118→10/118.
- Run 15 targeted: 20 requests no runner, 1 finding confirmado com evidence contract; scoreboard 10/118→10/118.
- Run 15 scored/blind: não executados. Precisão não calculada para nenhum novo modo; não há denominador de verdade independente. Candidatos/FP no lote Run 15: 0/0 registrados; isto não mede FP/precisão do produto.

## Provider, RAG e generalização

Provider não chamado: sem inventário seguro de modelo local e Run 13 0/10 schema-válido/model null. `rule` principal; `STATE/provider-run15.md`. Generalização bloqueada por falta de segundo alvo no SCOPE, `STATE/generalization-run15.md`. RAG/novelty/segunda iteração memory-skips não executados nesta run. Nenhum dado desta run ingerido no RAG.

## Invariantes, limitações e próximo passo

Evidence contract validado no arquivo runtime. Request ledger campaign-local: `STATE/run15-requests.json`; sem request body/token. Sanitização de evidência aplicada. Anti-overfit: snapshots só antes/depois do targeted. Compactação: summary mínimo e detalhes em artifacts. Sem browser dispatch, logo browse gate não aplicável. Ainda não há teste independente de desligar dependência in-process; o bypass unitário demonstra falha de import no runner sem módulo e não prova todas as dependências de runtime. Outros gates de runtime não foram revalidado por bypass nesta run.

Nota ofensiva: sem brute force/DoS, sem mutação de dados preexistentes, pagamento ou reset. Ações somente criação de contas/objeto sintético e leituras pareadas. O finding não extrapola impacto para dados reais.

Próximo passo DECLARADO: revisar a evidência/BOLA independentemente e fazer uma reprodução mínima de PoC autorizada; depois, implementar contratos separados para admin role/reset/business logic antes de executar essas classes. Não fazer scored/blind até todos os caminhos de execução e evidência específicos serem verificados; provider permanece rule.
