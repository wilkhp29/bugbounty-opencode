---
description: Verifica de forma independente e cética os candidatos pendentes em STATE/candidates.jsonl, só promovendo a "confirmado" com reprodução própria, evidência completa e estabilidade.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Delegue ao subagente `verifier` a verificação de todos os itens
`awaiting_verification` em `STATE/candidates.jsonl` (ou apenas o item
indicado abaixo). Reprodução independente do zero, explicações benignas
descartadas com teste, `stability_runs >= 2` antes de confirmar. Qualquer
item que não passar volta para `hypotheses.jsonl`/`ruled_out` com o motivo
exato.

Item específico (ID, opcional): $ARGUMENTS

Ao final, resuma: confirmados, rebaixados e por quê, e cole o resumo do
`python3 scripts/bb_lint.py`.
