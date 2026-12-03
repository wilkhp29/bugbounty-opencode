---
name: Bug Bounty Workflow
description: Planejar e conduzir campanhas autorizadas com escopo explícito, checklist mecânico, ledgers JSONL e verificação independente.
metadata:
  opencode/autoinvoke: false
---

# Fluxo de trabalho

Use esta skill ao planejar ou trabalhar numa campanha de bug bounty neste
repositório.

## Antes de agir

- Leia `STATE/SCOPE.md` antes de qualquer reconhecimento ou teste.
- Se alvos, exclusões ou regras de engajamento estiverem ausentes ou ambíguos,
  pare e peça esclarecimento. Nunca infira autorização.
- Comece por `/bb-init` se o escopo ainda não foi registrado, depois use
  `/bb-plan` para preparar um plano revisável. Planejamento não autoriza
  execução.
- Trabalhe só nos alvos explícitos e respeite limites e restrições do
  programa. Não faça DoS, engenharia social, destruição, movimentação lateral,
  nem escrita ou exclusão de dados reais de terceiros.

## Etapas

1. `/bb-init` registra programa, escopo, exclusões e regras em
   `STATE/SCOPE.md`.
2. `/bb-plan` cria `STATE/plan.md` sem executar testes.
3. `/bb-recon`, `/bb-mobile` e `/bb-cloud` cobrem apenas as superfícies
   autorizadas. Registre cada item do `STATE/checklist.md` em
   `STATE/activity.log`.
4. Mantenha `assets.jsonl`, `hypotheses.jsonl`, `candidates.jsonl` e
   `findings.jsonl` como fontes de verdade; os resumos Markdown são gerados
   pelo `scripts/bb_lint.py`.
5. `/bb-hypothesize` registra resultados e candidatos com evidência.
6. `/bb-verify` reproduz candidatos independentemente. Findings exigem campos
   completos, `stability_runs >= 2` e PoC em `STATE/pocs/`.
7. `/bb-lint` ou `/bb-status` verifica pendências mecânicas. Não declare
   cobertura completa enquanto houver bloqueios.
8. `/bb-report` produz o relatório para revisão humana. Nunca submeta nem
   contate o programa automaticamente.

## Integridade das evidências

- Preserve requests, responses, timestamps e passos reproduzíveis.
- Candidatos nunca são findings confirmados.
- Não coloque credenciais ou tokens reais em PoCs; use variáveis de ambiente.
- A execução de comandos shell pede aprovação no OpenCode.
