---
description: Re-executa o PoC de um finding confirmado para retestar se a falha ainda existe (ex. depois de uma correção reportada pelo programa).
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Encontre em `STATE/findings.jsonl` o finding indicado (por ID ou por
descrição curta) e localize o arquivo em `poc_path`
(`STATE/pocs/FIND-<id>.<ext>`). Antes de rodar, confirme que o ativo
continua em escopo em `STATE/assets.jsonl`/`STATE/SCOPE.md` — não reexecute
PoC contra algo que saiu do programa. Rode o PoC exatamente como está
salvo (sem "melhorar" nada na hora), e reporte:

- Se a falha ainda se reproduz → mantenha o finding como está.
- Se não reproduz mais → isso é um retest, não um descarte automático:
  rode pelo menos 2 vezes para confirmar estabilidade do "não reproduz" e
  então atualize o finding em `findings.jsonl` com uma nota de retest
  (data, resultado) — pergunte ao usuário se quer marcar como corrigido ou
  manter aberto até confirmação do programa.

Finding (ID ou descrição curta): $ARGUMENTS
