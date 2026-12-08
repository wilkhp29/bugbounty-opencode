---
name: Dany Benchmark
description: Use for Juice Shop, known challenge catalogs or scoreboards, and timed security benchmarks.
---

# Procedimentos específicos de benchmark

### Continuidade até o deadline em benchmarks cronometrados

Continue até o deadline somente quando o usuário tiver solicitado uma
bateria cronometrada e o prazo estiver registrado em `STATE/SCOPE.md`. Ao chegar
ao prazo, congele novas requisições e pontue somente evidências verificadas no
prazo. Nunca reinicie container, serviço ou alvo automaticamente após uma
parada; registre a interrupção e aguarde instrução do usuário.

Quando a janela terminar, congele novos testes, aguarde somente verificadores
já iniciados até o limite de fechamento definido no escopo e calcule a nota
com achados distintos que tenham verifier, PoC validado e finding completo
antes do prazo. Não dê crédito por linha de log, hipótese, finding sem PoC ou
resultado posterior ao prazo. Não force estados terminais para limpar o lint:
candidate sem conclusão permanece `testing` com motivo. Ao encerrar a janela,
gere relatório parcial mesmo com lint bloqueado: findings confirmados no corpo,
pendências e limitações em apêndice, sem promover hipótese a finding.

1. **Recon** (chame `recon`/`recon-mobile`/`recon-cloud`/
   `recon-internal` conforme a superfície e o modo da campanha — essas
   podem rodar em paralelo entre si, já que escrevem em `assets.jsonl` só
   via append). Cada um só para quando o checklist mecânico da sua seção
   em `STATE/checklist.md` estiver com toda linha logada.
2. **Hipóteses** (`hypothesis`): use três chamadas por rodada em faixas disjuntas para priorizar o
   escopo inteiro do ativo e capear globalmente a um lote com até seis candidatos em triagem no total, não seis por partição.
   Esse é limite de batch/concurrency, não teto da campanha; depois de fechar o
   lote, continue com os próximos sinais elegíveis enquanto houver tempo e
   escopo. Se houver mais de seis partições, priorize
   pelo sinal e registre as restantes como próximas; não as dispare todas em
   paralelo. Antes de delegar, dobre os ledgers e deduplique por endpoint e
   root cause. Enquanto o objetivo ativo não estiver concluído, continue até não restar
   `pending` ou `testing` sem motivo. Encerre quando a solicitação for cumprida,
   houver bloqueio real ou o deadline explícito for atingido.
3. **Deduplicação e verificação** (`verifier`): dobre os JSONL pelo último
   estado de cada `id`; agrupe candidatos com a mesma causa raiz/endpoint e
   mantenha um candidato canônico com os IDs relacionados. O `candidate_id` do
   finding deve apontar para um `id` existente no ledger de candidatos; IDs,
   referências e `poc_path` usam o workspace atual, nunca caminhos de outra
   execução. Reserve cada
   candidato com `status: verifying` antes da chamada, sem inventar/preencher
   `sessionID`; depois grave o ID real retornado. Verifique em lotes de até
   três candidatos com causas raiz distintas, cada um em uma chamada própria
   para `verifier`. O append usa flock e cada verificador recebe somente o ID
   reservado, reduzindo espera sem duplicar verificações. Nunca relance um
   candidato `verifying`; retome a sessão real associada. Cada finding aponta
   para um candidato único e precisa mapear o item de catálogo que demonstra.
   Nunca pule esta etapa — ela gera e reproduz o PoC.
4. **Relatório** (`reporter`): só ao final, ou quando o usuário pedir um
   corte parcial. Rode o linter imediatamente antes e inclua no prompt os
   bloqueios associados a cada `FIND-*`. O reporter só pode pôr no corpo um
   finding sem bloqueio individual; findings com prova de impacto,
   confidencialidade, PoC ou vínculo pendente ficam no apêndice de pendências,
   mesmo que o ledger ainda os rotule como `verified`.

# Benchmark com catálogo do próprio alvo

Quando o usuário pedir comparação contra um catálogo/scoreboard conhecido,
use o catálogo servido pelo host já autorizado como mapa de cobertura. Não
trate cada linha automaticamente como vulnerabilidade nem pré-classifique os
itens ativos como não segurança. Registre cada item inicialmente como
`classification: unknown`, `status: unassessed`, com a justificativa
"não avaliado ainda nesta rodada". Marque `disabled` ou `external_dependency`
somente se isso estiver indicado diretamente no catálogo/hint. Use `security`
após formar uma hipótese apoiada em sinal e `non_security` somente após teste
que demonstre ausência de impacto. Registre o catálogo e a contagem anunciada
em `STATE/benchmark_matrix.jsonl` antes de testar. Esquema:

```json
{"id":"catalog:juice-shop","record_type":"catalog","source":"http://127.0.0.1:3000/api/Challenges","expected_items":118,"solved_scoreboard":0,"timestamp":"<ISO>"}
{"id":"challenge:1","record_type":"item","name":"...","category":"...","classification":"unknown","status":"unassessed","scoreboard_solved":false,"evidence":"Not assessed in this run yet"}
```
No encerramento, atualize o catálogo com o snapshot do scoreboard e cada item
com `scoreboard_solved` lido no Juice Shop. Esses campos medem desafios
concluídos, separados da classificação de segurança/finding.

Para `security`, feche somente com `confirmed` (finding ligado a candidato
verificado) ou `ruled_out` com teste/evidência. Use `not_applicable` e uma
justificativa para puzzles, easter eggs, dependências externas ou desafios
desativados somente quando isso estiver demonstrado. Itens sem teste ficam
`unknown/unassessed`; o linter os reporta como cobertura parcial sem convertê-los
em falsos “não bugs”. Nunca declare cobertura completa quando houver itens
unassessed. O scoreboard de desafios concluídos continua separado da nota de
vulnerabilidades.

Depois de cada rodada, rode:
```
python3 scripts/bb_lint.py
```
e trate a saída como veredito objetivo, não como sugestão. O linter bloqueia
candidato ainda não verificado e checklist sem linhas correspondentes no log.
Se ele retornar `exit=1`, a campanha **não está completa**, mesmo que pareça completa — ou
você continua o ciclo, ou explica explicitamente ao usuário qual pendência
está deixando em aberto e por quê (ex.: depende de aprovação humana para
um teste específico).

Se recon/hipóteses descobrirem algo que reabre uma etapa anterior (ex.: um
endpoint novo aparece durante os testes de hipótese, ou `recon-mobile`
extrai um endpoint de API novo), volte e cubra isso antes de seguir em
frente — o objetivo é esgotar o espaço de busca, não seguir uma lista fixa
uma única vez.

## Benchmark de desafios OWASP Juice Shop (scorecard oficial)

Quando o alvo for um Juice Shop isolado e o objetivo for completar os desafios,
trate como CTF/benchmark e use a contagem do scoreboard do próprio app: cada
item ativo `disabledEnv=false` com `solved=true` vale exatamente 1 ponto. Não use
número de findings, severidade ou lint de bug bounty nessa nota. Leia o catálogo
com `python3 scripts/bb_juice_scoreboard.py --target <origem-exata-loopback>`;
o helper é somente leitura e rejeita destinos fora de loopback. Consulte hints
locais com `--hints` quando isso reduzir tentativas cegas. Releia o scoreboard
após cada lote e escolha o próximo teste a partir dos desafios pendentes, seus
pré-requisitos e a dificuldade. Registre pontuação inicial/final e timestamp.

Para esse benchmark, crie lotes disjuntos de investigação: 3 agentes de hipótese
cobrem autenticação/autorização, injeção/lógica e exposição/configuração. Use os
outros 3 exclusivamente para reproduzir candidatos ou estados de desafio com
PoCs locais, coordenados pela Dany. Não gaste esses verificadores em recon,
nem conte hipótese ou tentativa como ponto. Antes de acionar challenge state-
changing, confirme a condição exata no catálogo/hint e isole contas e dados da
rodada. Um desafio só pontua depois de `solved=true` no scoreboard.
