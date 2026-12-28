# Run 14 — relatório parcial

Data: 2026-12-28. Escopo estrito: `http://localhost:3000` (Juice Shop lab). Nenhum segundo lab consta no SCOPE.

## Path check e autorização

Path check OK: PWD igual a `/home/wilkhp29/workroot/bugbounty-opencode`; SHA-256 de `STATE/run12-report.md` = `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`. Registrado em `STATE/path-check.md`.

A seção `LAB_AUTHORIZATIONS` foi registrada em `STATE/SCOPE.md` com as operações limitadas a fixtures desta run e a proibição de mutar dados preexistentes, brute force/DoS, enumeração massiva e pagamento real. Duas contas novas foram criadas (HTTP 201), login retornou 200 e `whoami` autenticou ambas com IDs 45 e 46. Registro sanitizado em `STATE/run14-identities.json`; credenciais/tokens não foram persistidos.

## Estado de execução e bloqueio

Snapshot pré-probe: 10/118 (IDs existentes registrados em `STATE/benchmark-run14-before.json`). Não foi executado o lote targeted, nem scored/blind. Após a verificação das identidades, o processo terminou e descartou credenciais em memória; elas não podem ser recuperadas de arquivo. Um pedido subsequente com token inválido ao whoami respondeu 200 com identidade vazia, que não valida autenticação. Não prossegui com requests autenticadas porque o contrato exige provar identidade através do mesmo transporte e manter credenciais em memória do próprio processo de teste. O helper existente `run8_engine.py` usa credenciais fixas antigas, estado externo em `/tmp/opencode/run8`, e seu `main()` recria/usa dados; não foi reutilizado sem auditoria e adaptação. Também não foi demonstrado bypass/wiring do helper para o caminho ativo desta run. Resultado: fase interrompida antes de probes positivos; nenhuma inferência negativa.

## Provider

A medição final de Run 14 não foi executada. A medição Run 13 reportou 0/10 schema-válido e modelo servido null; não reutilizar credenciais/provider nem mudar modelo sem verificação do modelo local disponível. Rule segue principal por decisão conservadora, mas a tentativa final Run 14 permanece pendente.

## Generalização

Pendente (`blocked-por-segundo-lab`): somente localhost:3000 está no SCOPE. Sem comparativo e sem alegação de overfit.

## Métricas separadas

- Run 12 scored: 55 iterações, 3 findings com evidência de runtime, benchmark 10/118→10/118.
- Run 12 blind: 55 iterações, 3 findings com evidência de runtime, scoreboard pós-run 10/118.
- Run 12 targeted: 63 iterações, 3 findings com evidência de runtime, benchmark 10/118→10/118.
- Run 14 targeted/scored/blind: zero probes positivos executados; denominador/precisão não medidos. O scoreboard Run 14 pós-probe não foi obtido; não há X pós-run confirmado.

## Confirmados reais

Nenhum novo nesta run. Os três findings da Run 12 permanecem referenciados em `STATE/run12-report.md` e em `/tmp/opencode/run12-scored/evidence/`: `run12-scored-bola-ee79529b43` (GET `/api/BasketItems/39`), `run12-scored-bola-e747bcef25` (GET `/rest/basket/10`) e `run12-scored-sensitive_data-10c7d9338a` (GET `/api/Users`). Não foram reproduzidos nesta run.

## Limitações, nota ofensiva e próximo passo

Sem brute force, DoS, mutação de objetos preexistentes, resets, tentativas de XSS/CSRF ou mass assignment nesta run. O estado é parcial, não coverage-complete; requests totais não são apresentados como contagem autoritativa pois não havia contador campaign-local por dispatch ativo. RAG, benchmark pós-probe, segunda iteração/memory-skips e avaliação de false positives/precisão não foram executados.

Próximo passo declarado: implementar/adaptar helper de sessão em processo único que crie A/B, confirme whoami pelo transporte exato, faça um canário test-owned, registre cada request e use `bb_evidence.py` durante o probe; verificar o caminho ativo e o bypass antes de retomar qualquer batch. Depois disso, targeted serial dentro de 300 requests/15 min; medir scoreboard depois; só então scored e blind em execuções separadas. Provider local só após inventário seguro e seleção validada; manter rule principal até >=8/10 schema-válido e wiring demonstrado.
