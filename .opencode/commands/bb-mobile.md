---
description: Roda o reconhecimento/engenharia reversa estática de um app mobile em escopo (APK/IPA), seguindo o checklist "mobile".
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Confirme em `STATE/SCOPE.md` que o app mobile indicado está explicitamente
em escopo (nome do pacote/bundle id, origem do binário). Se estiver,
delegue ao subagente `recon-mobile` a cobertura do checklist "mobile" de
`STATE/checklist.md` para esse app, incluindo a extração de endpoints de
API para alimentar `recon`/`hypothesis`. Pare e pergunte se a origem do
binário for duvidosa (não oficial) ou se o app não estiver listado.

App/pacote (nome, bundle id ou link oficial da loja): $ARGUMENTS

Ao final, cole o resumo do `python3 scripts/bb_lint.py`.
