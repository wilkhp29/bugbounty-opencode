---
description: Mostra o estado mecânico atual da cobertura (via scripts/bb_lint.py), não uma autoavaliação do agente.
agent: bugbounty
subagent: false
---

Rode `python3 scripts/bb_lint.py` e me mostre a saída completa (resumo +
avisos + bloqueantes). Em seguida, em 2-3 frases, explique o que fazer a
seguir para resolver os itens bloqueantes mais importantes, priorizando
findings com campos faltando/estabilidade baixa, depois hipóteses abertas,
depois checklist de recon pendente.
