---
description: Roda só o gate mecânico (scripts/bb_lint.py) sem delegar nada — útil para checar rápido entre sessões.
subagent: false
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Rode no terminal:

!`python3 scripts/bb_lint.py`

Mostre a saída acima exatamente como veio (não resuma nem suavize), e
aponte em uma frase se a campanha pode ou não ser considerada completa
neste momento.
