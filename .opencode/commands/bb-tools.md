---
description: Mapeia quais ferramentas de segurança estão disponíveis no sistema (Kali ou outro) e salva em STATE/tools.md para os agentes consultarem.
subagent: false
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Rode no terminal:

!`python3 scripts/bb_tools.py`

Mostre o resultado e lembre: essa lista é só um catálogo comum, não é
fechada — qualquer agente pode e deve testar `which <ferramenta>` para
qualquer outra ferramenta do Kali (ou instalada manualmente) que ajudar em
alguma etapa do checklist, mesmo que não esteja no catálogo, e usar
livremente a que fizer mais sentido para o alvo em questão.
