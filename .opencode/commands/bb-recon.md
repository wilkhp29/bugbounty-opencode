---
description: Roda o ciclo de reconhecimento exaustivo (web/API/infra) até esgotar novos ativos, usando o checklist mecânico.
agent: bugbounty
---

Confira `STATE/SCOPE.md`. Se existir e estiver preenchido, delegue ao
subagente `recon` o reconhecimento de superfície web/API/infra, seguindo a
seção "web" e "api" de `STATE/checklist.md`. Continue até que
`python3 scripts/bb_lint.py` não aponte nenhum ativo em escopo com
checklist pendente. Ao final, resuma: total de ativos, novos nesta sessão,
marcados "a verificar" por ambiguidade de escopo, e cole o resumo do
`bb_lint.py`.

Alvo específico (opcional): $ARGUMENTS
