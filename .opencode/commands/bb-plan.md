---
description: Cria plano revisável a partir do escopo registrado, sem executar testes.
agent: bugbounty
---

Delegue ao agente `bb-plan` a leitura de `STATE/SCOPE.md` e
`STATE/checklist.md` e a criação de `STATE/plan.md`. Apenas planeje; não faça
recon, requests, varreduras ou exploração. Se faltarem dados de autorização,
faça perguntas e pare.

Foco opcional: $ARGUMENTS
