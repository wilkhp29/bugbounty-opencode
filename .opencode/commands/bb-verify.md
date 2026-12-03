---
description: Verifica de forma independente e cética os candidatos pendentes em STATE/candidates.jsonl, só promovendo a "confirmado" com reprodução própria, evidência completa e estabilidade.
agent: bugbounty
---

Delegue ao subagente `verifier` a verificação de todos os itens
`awaiting_verification` em `STATE/candidates.jsonl` (ou apenas o item
indicado abaixo). Reprodução independente do zero, explicações benignas
descartadas com teste, `stability_runs >= 2` antes de confirmar. Qualquer
item que não passar volta para `hypotheses.jsonl`/`ruled_out` com o motivo
exato.

Item específico (ID, opcional): $ARGUMENTS

Ao final, resuma: confirmados, rebaixados e por quê, e cole o resumo do
`python3 scripts/bb_lint.py`.
