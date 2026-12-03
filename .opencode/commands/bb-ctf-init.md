---
description: Registra um desafio de CTF; se o pedido for resolvê-lo, segue automaticamente para investigação.
agent: ctf-solver
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Leia a conversa e anexos. Infira CTF e categoria pelo contexto; não peça ao
usuário para informar o modo. Registre em `STATE/SCOPE.md` o alvo e os dados
já disponíveis. O formato da flag é opcional e deve ser descoberto no desafio.
Não pergunte por serviços/arquivos alternativos antes de examinar o alvo
fornecido.

Dados fornecidos pelo usuário (use a conversa e anexos; pergunte apenas uma
vez, em uma pergunta agrupada, se não existir nenhum alvo ou artefato):

$ARGUMENTS

Se o pedido original for resolver o desafio, registre o contexto e continue
imediatamente chamando `ctf-solver`; não exija uma segunda chamada.
