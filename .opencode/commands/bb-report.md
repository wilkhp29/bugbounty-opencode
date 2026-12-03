---
description: Gera STATE/report.md apenas com findings confirmados, com apêndices de cobertura e itens fora de escopo.
agent: bugbounty
---

Delegue ao subagente `reporter` a geração de `STATE/report.md` a partir de
`STATE/findings.md` (apenas findings confirmados pelo verifier), incluindo
os apêndices de cobertura (`STATE/hypotheses.md`, `STATE/assets.md`) e fora
de escopo. Não inclua candidatos não verificados no corpo do relatório.

Ao terminar, me avise que o relatório está pronto para revisão humana antes
de qualquer submissão ao programa — não envie nada automaticamente.
