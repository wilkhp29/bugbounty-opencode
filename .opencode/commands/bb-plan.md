---
description: Cria plano revisável a partir do escopo registrado, sem executar testes.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Delegue ao agente `bb-plan` a leitura de `STATE/SCOPE.md` e
`STATE/checklist.md` e a criação de `STATE/plan.md`. Apenas planeje; não faça
recon, requests, varreduras, exploração ou subagentes. Não invente limites
quantitativos nem peça confirmações opcionais. Se faltar dado essencial de autorização, faça uma única pergunta agrupada e
pare. Não peça reconfirmação de autorização explícita no escopo e não convide a
iniciar a execução ao encerrar um pedido somente de planejamento.

Foco opcional: $ARGUMENTS
