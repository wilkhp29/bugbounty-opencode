---
description: Resolve o desafio de CTF registrado em STATE/SCOPE.md — hipóteses priorizadas com retomada após falhas.
agent: ctf-solver
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Use a conversa, anexos, arquivos do projeto e `STATE/SCOPE.md` como contexto.
Se já foi fornecido um alvo ou arquivo, não peça novamente modo, porta, arquivo
alternativo ou formato da flag. Infira e registre o modo `ctf` se necessário;
descubra serviços no host exato informado e infira o padrão da flag pelo
desafio. Chame `ctf-solver`. Priorize hipóteses pelo sinal das evidências e,
após cada falha, registre o resultado e retome a fila na próxima hipótese mais
forte. Continue até capturar e verificar a flag ou até testar os itens
pertinentes de alto sinal; nesse segundo caso, reporte o que foi coberto e o
que permanece pendente com o motivo. Não pare após uma tentativa sem sucesso.

Foco específico, se eu quiser direcionar (ex. "acho que é um format
string", opcional): $ARGUMENTS

Ao final, mostre a flag encontrada (se achou) e cole o resumo do
`python3 scripts/bb_lint.py`.
