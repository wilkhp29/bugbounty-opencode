---
name: Bug Bounty Workflow
description: Planejar e conduzir campanhas de bug bounty autorizadas com escopo explícito, evidência reproduzível e verificação independente.
metadata:
  opencode/autoinvoke: false
---

# Fluxo de trabalho

Use esta skill quando o usuário pedir para planejar ou trabalhar em uma
campanha de bug bounty com os arquivos deste repositório.

## Antes de agir

- Leia `STATE/SCOPE.md` antes de qualquer reconhecimento ou teste.
- Se o escopo, exclusões ou regras de engajamento estiverem ausentes ou
  ambíguos, pare e pergunte. Nunca derive autorização de contexto externo.
- Comece com `/bb-plan`. Planejamento não autoriza execução.
- Não faça testes fora dos alvos explícitos; respeite limites e restrições do
  programa. Não execute DoS, destruição, engenharia social ou acesso a dados
  reais de terceiros.

## Etapas

1. `/bb-init` registra o programa e suas regras em `STATE/SCOPE.md`.
2. `/bb-plan` cria um plano revisável em `STATE/plan.md`, sem executar testes.
3. `/bb-recon` mapeia ativos dentro do escopo e registra fontes.
4. `/bb-hypothesize` documenta cada hipótese e sua evidência.
5. `/bb-verify` exige reprodução independente antes de confirmar findings.
6. `/bb-report` inclui apenas findings confirmados e deixa o envio para decisão
   humana.

## Integridade das evidências

- Preserve requests, responses, timestamps e passos reproduzíveis.
- Candidatos nunca são findings confirmados.
- Não declare cobertura completa enquanto existirem hipóteses pendentes.
- Não submeta relatórios nem contate programas automaticamente.
