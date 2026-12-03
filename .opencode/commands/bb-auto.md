---
description: Roda o ciclo inteiro sozinho — tools, recon (web/mobile/cloud conforme escopo), hipóteses em paralelo, verificação com PoC, relatório — parando só quando o gate mecânico ficar limpo ou precisar de uma decisão sua.
agent: bugbounty
---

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
3. Hipóteses: use uma instância `hypothesis` por rodada, cobrindo o ativo e
   partições priorizadas em ordem, sem ultrapassar seis candidatos agregados.
   Leia/deduplique os registros antes da próxima rodada.
4. Verificação: dobre `candidates.jsonl` pelo último estado, deduplique por
   causa raiz e verifique um candidato por vez. Marque-o `verifying` antes
   da chamada e guarde o `sessionID`; retome essa sessão em vez de iniciar
   outra verificação. Só marque `verified` com finding/PoC reproduzido ou
   `rejected` com o motivo.
5. Relatório: só gere automaticamente quando o lint estiver limpo (ou
   quando eu pedir um corte parcial no meio do processo).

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
