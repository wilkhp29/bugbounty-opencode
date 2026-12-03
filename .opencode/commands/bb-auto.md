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
3. Hipóteses: dispare os 3 subagents `hypothesis` em paralelo (modo
   paralelo descrito no seu próprio prompt), até não sobrar hipótese
   pendente.
4. Verificação: `verifier` para todo candidato, gerando PoC.
5. Relatório: só gere automaticamente quando o lint estiver limpo (ou
   quando eu pedir um corte parcial no meio do processo).

Não me pergunte "posso continuar?" a cada etapa — continue sozinho e só me
avise quando: (a) terminar de verdade (lint limpo), (b) encontrar algo que
precisa da minha decisão, ou (c) passar muito tempo sem progresso (duas
rodadas seguidas sem nenhum item novo) — nesse caso, pare, resuma o estado
e pergunte o que priorizar.

A cada etapa concluída, me dê uma linha curta de status (não uma narração
longa) e siga para a próxima sozinho.
