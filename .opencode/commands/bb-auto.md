---
description: Roda o ciclo inteiro sozinho — tools, recon (web/mobile/cloud conforme escopo), hipóteses em paralelo, verificação com PoC, relatório — parando só quando o gate mecânico ficar limpo ou precisar de uma decisão sua.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Rode a campanha inteira de ponta a ponta, sem eu precisar digitar cada
etapa, usando o escopo já registrado em `STATE/SCOPE.md` (se não existir,
pare e peça para eu rodar `/bb-init` primeiro).

Siga esta ordem, repetindo o ciclo até `python3 scripts/bb_lint.py` não
apontar mais nenhuma pendência bloqueante, ou até esbarrar em algo que
exige minha decisão (ambiguidade de escopo, ação potencialmente destrutiva,
ou um candidato de alto impacto que você prefere confirmar comigo antes de
ir mais fundo):

1. `python3 scripts/bb_tools.py` (uma vez, no início, para saber o que está
   disponível no ambiente).
2. Recon: `recon` para web/API, e `recon-mobile`/`recon-cloud` só para o
   que estiver de fato em escopo.
3. Recon e hipóteses: faça o mapa mínimo primeiro e inicie três instâncias `hypothesis` em faixas disjuntas (auth/autorização;
   injeção/lógica; exposição/configuração) assim que surgirem endpoints; deixe
   o recon passivo continuar em paralelo. Deduplicate por causa-raiz e limite
   a fila a seis candidatos únicos.
4. Verificação: dobre `candidates.jsonl` pelo último estado, deduplique por
   causa raiz, e reserve até três candidatos distintos por lote. Marque cada
   um `verifying` antes da chamada, sem sessionID fictício; guarde o ID real
   retornado e retome a sessão existente. Os três verificadores servem exclusivamente para confirmação e PoC; não os use em recon ou hipóteses. Após cada lote, continue com os
   próximos candidatos até o orçamento/escopo terminar. Só marque `verified`
   com finding/PoC reproduzido ou `rejected` com o motivo.
5. Relatório: gere ao encerrar a janela ou quando eu pedir. Se o lint estiver
   bloqueado, ainda produza relatório parcial: findings confirmados no corpo,
   pendências e limitações em apêndice. Nunca force status terminal para
   limpar lint nem inclua hipótese/candidato não confirmado como finding.

Não me pergunte "posso continuar?" a cada etapa — continue sozinho e só me
avise quando: (a) terminar de verdade (lint limpo), (b) encontrar algo que
precisa da minha decisão, ou (c) passar muito tempo sem progresso (duas
rodadas seguidas sem nenhum item novo) — nesse caso, pare, resuma o estado
e pergunte o que priorizar.

A cada etapa concluída, me dê uma linha curta de status (não uma narração
longa) e siga para a próxima sozinho. Subagentes do OpenCode V2 rodam em
segundo plano e a ferramenta exige `agent`, `description` e `prompt`.
Não espere com comandos shell repetidos, `echo` ou `sleep`; use o evento de
retorno. Se o turno encerrar antes do retorno, reporte a sessão pendente e
retome-a no mesmo chat — nunca duplique o trabalho nem declare conclusão.
