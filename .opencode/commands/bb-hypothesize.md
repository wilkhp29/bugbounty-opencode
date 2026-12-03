---
description: Gera e testa hipóteses de vulnerabilidade para os ativos já mapeados, até esgotar a lista de hipóteses pendentes.
agent: bugbounty
---

Delegue ao subagente `hypothesis` a cobertura de `STATE/assets.md`
(apenas itens em escopo). Para cada ativo/endpoint sem hipóteses completas
em `STATE/hypotheses.md`, gere e teste as famílias de hipótese descritas no
prompt do agente, registrando todo resultado (descartado com motivo, ou
candidato com evidência). Não finalize enquanto houver linha "não testado"
ou "testando" para algo em escopo, a menos que eu peça para focar em um
subconjunto específico.

Filtro opcional (ativo, endpoint ou família de hipótese específica, se eu
não quiser rodar tudo agora): $ARGUMENTS

Ao final, resuma: quantas hipóteses testadas nesta sessão, quantas
descartadas, quantas viraram candidatas (e quais, resumidamente — detalhe
completo fica em STATE/candidates.md).
