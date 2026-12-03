---
description: Roda o reconhecimento de exposição de infraestrutura cloud em escopo, seguindo o checklist "cloud".
agent: bugbounty
---

Confirme em `STATE/SCOPE.md` que a infraestrutura cloud do alvo é coberta
pelo programa (atenção a exclusões de CDN/terceiros). Delegue ao subagente
`recon-cloud` a cobertura do checklist "cloud" de `STATE/checklist.md`.
Lembre o agente: nunca escrever/apagar dado real em bucket exposto, nunca
reclamar um recurso para "provar" subdomain takeover sem aprovação do
usuário.

Filtro opcional (um recurso/domínio específico): $ARGUMENTS

Ao final, cole o resumo do `python3 scripts/bb_lint.py`.
