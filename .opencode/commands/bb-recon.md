---
description: Roda o ciclo de reconhecimento exaustivo até esgotar novos ativos.
agent: bugbounty
---

Confira `STATE/SCOPE.md`. Se existir e estiver preenchido, delegue ao
subagente `recon` para rodar o processo de reconhecimento descrito no seu
próprio prompt, em cima dos alvos do escopo. Continue rodando rodadas até
ele reportar uma rodada sem ativos novos, cobrindo pelo menos duas fontes/
técnicas independentes por camada. Ao final, resuma para mim: total de
ativos, quantos novos nesta sessão, e quantos marcados como "a verificar"
por ambiguidade de escopo.

Alvo específico (opcional, se eu quiser focar em um ativo já conhecido em
vez de escopo inteiro): $ARGUMENTS
