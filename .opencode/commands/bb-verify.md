---
description: Verifica de forma independente e cética os candidatos pendentes em STATE/candidates.md, só promovendo a "confirmado" com reprodução própria e evidência completa.
agent: bugbounty
---

Delegue ao subagente `verifier` a verificação de todos os itens
"aguardando verificação" em `STATE/candidates.md` (ou apenas o item indicado
abaixo, se houver). Ele deve reproduzir cada um de forma independente, do
zero, e só promover a `STATE/findings.md` o que atender a todos os
critérios do seu próprio prompt (reprodução própria, evidência objetiva,
explicações benignas descartadas, impacto concreto, estabilidade). Qualquer
item que não passar volta para hipóteses/descartados com o motivo exato.

Item específico (ID ou descrição curta, opcional): $ARGUMENTS

Ao final, resuma: quantos confirmados, quantos rebaixados e por quê.
