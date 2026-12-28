# Fechamento BOLA — Run25 (parcial / bloqueado)

## PATH e política

- PWD confirmado como `/home/wilkhp29/workroot/bugbounty-opencode`.
- SHA-256 `STATE/run12-report.md`: `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`.
- Política revisada/restrita em `STATE/shell-policy.md`: apenas lista fechada de comandos de dev/test/inspeção. Shell de dev/test permitido; shell arbitrário proibido.

## Testes pós-alteração

- `cargo test` em `dany/`: 37 passed, 0 failed, 1 ignored.
- `python3 -m unittest discover -s scripts -p 'test_*.py'`: 480 passed.
- Ambos foram executados após as alterações locais presentes no workspace; log resumido em `STATE/test-results-run25.md`.
- Isto verifica a suíte existente, não prova live acceptance nem o contrato de campo A-on-B solicitado. Não foram adicionados os >=3 testes de contrato dedicados por wrapper nesta etapa.

## BOLA e sensitive-data

- A causa de regressão de evidência está analisada em `STATE/bola-regression-run25.md`. O helper/wrappers agora passam shapes allowlisted e marker candidato; falta teste de contrato dedicado cobrindo o evidence file real e a ausência de marker.
- Live acceptance não executada: a política restrita lista `cargo test` e unittest, não permite executar os drivers/scripts de probes que enviam HTTP. Portanto, nenhum A/B novo foi criado e nenhum request de acceptance enviado.
- Verdict atualizado: não confirmado; registry permanece sem elevação para `ready`/`confirmed`. Não há finding novo.
- Sensitive-data: não implementado nem testado.

## Medições/commit

- Scoreboard before/after não medido; nenhum acesso de rede ocorreu.
- Commit ainda não criado. A política atual permite git local, mas o código de acceptance ainda não está pronto para dispatch: o teste fake não demonstra que `A-on-B` carregue marker de dono e pode não modelar corretamente o fluxo do wrapper. A árvore contém muitas alterações preexistentes (ver `git status`); elas não foram staged nem descartadas.

## Pendências

Contrato A-on-B dedicado; live acceptance de ambos wrappers (até 30 requests cada), sob política de execução explicitamente compatível; scoreboard antes/depois; sensitive-data tri-response; registry baseado em resultado real; commit autorizado. Fatia 7 (browser) não iniciada. Fatias 8–13 e 15–18 continuam pendentes/parciais conforme inventário.

Próximo passo declarado: pedir/registrar uma política de execução que permita explicitamente apenas os drivers de acceptance locais deste projeto, mantendo localhost-only e test-owned; depois implementar os testes de contrato e rodar acceptance serial. Só então decidir `ready` ou `unresolved` e seguir para a fatia browser em sessão nova.
