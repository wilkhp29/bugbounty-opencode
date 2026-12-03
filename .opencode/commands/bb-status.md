---
description: Mostra o estado mecânico atual da cobertura (via scripts/bb_lint.py), não uma autoavaliação do agente.
agent: dany
subagent: false
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Rode `python3 scripts/bb_lint.py` e me mostre a saída completa (resumo +
avisos + bloqueantes). Em seguida, em 2-3 frases, explique o que fazer a
seguir para resolver os itens bloqueantes mais importantes, priorizando
findings com campos faltando/estabilidade baixa, depois hipóteses abertas,
depois checklist de recon pendente.
