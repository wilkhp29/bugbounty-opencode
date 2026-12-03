---
description: Roda o reconhecimento de exposição de infraestrutura cloud em escopo, seguindo o checklist "cloud".
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Confirme em `STATE/SCOPE.md` que a infraestrutura cloud do alvo é coberta
pelo programa (atenção a exclusões de CDN/terceiros). Delegue ao subagente
`recon-cloud` a cobertura do checklist "cloud" de `STATE/checklist.md`.
Lembre o agente: nunca escrever/apagar dado real em bucket exposto, nunca
reclamar um recurso para "provar" subdomain takeover sem aprovação do
usuário.

Filtro opcional (um recurso/domínio específico): $ARGUMENTS

Ao final, cole o resumo do `python3 scripts/bb_lint.py`.
