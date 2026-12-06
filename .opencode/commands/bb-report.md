---
description: Gera STATE/report.md apenas com findings confirmados (web/API/mobile/cloud), com apêndices de cobertura, fora de escopo e limitações.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Rode `python3 scripts/bb_lint.py` primeiro e passe o resumo ao subagente
`reporter`. Mesmo com pendências bloqueantes, gere relatório parcial sem nova
pergunta, pois o pedido deste comando já autoriza a geração. Identifique o
estado do lint e as limitações em apêndice. Delegue ao subagente `reporter` a geração de
`STATE/report.md` a partir de `STATE/findings.jsonl`, com os apêndices de
cobertura (`STATE/checklist.md` x `STATE/assets.jsonl`), fora de escopo e
limitações. Não inclua candidatos não verificados no corpo do relatório.

Ao terminar, avise que o relatório está pronto para revisão humana antes de
qualquer submissão ao programa.
