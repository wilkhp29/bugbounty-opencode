---
description: Cria um plano revisável para a campanha a partir do escopo, sem executar testes.
agent: bugbounty
---

Delegue ao subagente `bb-plan` a leitura de `STATE/SCOPE.md` e
`STATE/checklist.md`, e a criação de `STATE/plan.md`. Não execute recon,
requests ou testes. Se faltarem dados explícitos de autorização, liste as
lacunas e pare.

Foco opcional: $ARGUMENTS
