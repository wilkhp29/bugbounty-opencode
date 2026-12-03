---
name: Bug Bounty Workflow
description: Planejar campanhas autorizadas de bug bounty, pentest ou CTF com escopo explícito, evidências e verificação documentada.
metadata:
  opencode/autoinvoke: false
---

# Fluxo

Use esta skill ao planejar ou trabalhar em uma campanha com os arquivos deste
repositório.

- Leia `STATE/SCOPE.md` antes de qualquer reconhecimento ou teste.
- Peça esclarecimento quando faltarem alvos, limites ou autorização; não infira
  escopo.
- Use `/bb-plan` para preparar `STATE/plan.md`; o plano não autoriza execução.
- Bug bounty: `/bb-init`, `/bb-recon`, superfícies mobile/cloud se autorizadas,
  `/bb-hypothesize`, `/bb-verify`, `/bb-report`.
- Pentest interno: confirme ranges, janela, objetivo e regras de lockout antes
  de `/bb-internal`; ações de movimento lateral dependem de autorização clara.
- CTF: use `/bb-ctf-init` e `/bb-ctf-solve` apenas para o desafio e endpoint
  fornecidos; nunca escaneie a infraestrutura da plataforma.
- Use os JSONL como fonte de verdade e o checklist/activity log como registros.
  Candidatos não são findings confirmados; guarde PoCs sem credenciais reais.
- Shell pede aprovação no OpenCode. O relatório final fica para revisão humana;
  nunca submeta nem contate programas automaticamente.
