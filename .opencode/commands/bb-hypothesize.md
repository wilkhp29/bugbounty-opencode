---
description: Gera e testa hipóteses de vulnerabilidade (web/API/mobile/cloud) para os ativos já mapeados, até esgotar a lista pendente.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Delegue ao subagente `hypothesis` a cobertura de `STATE/assets.jsonl`
(apenas `in_scope: true`), para todas as famílias aplicáveis à superfície
de cada ativo (`checklist_surface`: web/api/mobile/cloud). Não finalize
enquanto `python3 scripts/bb_lint.py` apontar hipótese `pending`/`testing`
para algo em escopo, a menos que eu peça para focar em um subconjunto.

Filtro opcional (ativo, superfície ou família específica): $ARGUMENTS

Ao final, resuma: hipóteses testadas, descartadas, viradas candidatas, e
cole o resumo do `bb_lint.py`.
