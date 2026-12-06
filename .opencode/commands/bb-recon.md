---
description: Roda o ciclo de reconhecimento exaustivo (web/API/infra) até esgotar novos ativos, usando o checklist mecânico.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Confira `STATE/SCOPE.md`. Se existir e estiver preenchido, delegue ao
subagente `recon` o reconhecimento de superfície web/API/infra em cada origem
exata explicitamente permitida, seguindo a seção "web" e "api" de
`STATE/checklist.md`. Não encerre por limite arbitrário de hipóteses. Continue até que
`python3 scripts/bb_lint.py` não aponte item ausente, falho ou bloqueado. O
checklist mede avaliação registrada, não profundidade; reporte separadamente
itens `observed`, `attempted`, legado `ran`, falhas, bloqueios e N/A estrutural.
Não classifique cobertura observada como 100% sem evidência concreta para cada
item. Ao final, resuma: total de ativos, novos nesta sessão, marcados
"a verificar" por ambiguidade de escopo, origens/itens bloqueados, e cole o
resumo do `bb_lint.py`.

Alvo específico (opcional): $ARGUMENTS
