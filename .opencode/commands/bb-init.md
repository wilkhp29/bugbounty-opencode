---
description: Cria/atualiza STATE/SCOPE.md com o escopo e regras de engajamento do programa antes de iniciar qualquer teste.
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Leia a conversa, anexos e arquivos do projeto antes de perguntar. Não use
`STATE/SCOPE.md` da raiz compartilhada. Peça à Dany para escolher um slug do
programa e criar um `run_id` exclusivo em `programs/<program_slug>/<run_id>/`,
ou reutilizar o workspace indicado quando esta for uma retomada. Infira
automaticamente `bug_bounty` ou `pentest` quando o contexto
permitir; o usuário não precisa escolher um modo. Reutilize todos os dados já
fornecidos e faça no máximo uma pergunta agrupada pelos campos essenciais que
realmente faltarem. Não pergunte por formato de flag ou serviços opcionais.

$ARGUMENTS

Crie ou atualize `programs/<program_slug>/<run_id>/STATE/SCOPE.md` com, no mínimo:

Antes de iniciar o ciclo, confira os scripts da raiz do repositório. Se algum
script operacional estiver ausente no workspace, use os scripts canônicos da
raiz pelo caminho relativo correto ou copie apenas os helpers necessários
(`bb_append.sh`, `bb_activity.sh`, `bb_lint.py`, `bb_tools.py` e `bb_timer.py`)
para `<workspace_root>/scripts/`, sem substituir versões locais mais novas.

- Nome do programa e plataforma (HackerOne, Bugcrowd, privado, etc.).
- Domínios/IPs/apps explicitamente dentro do escopo.
- O que está explicitamente fora de escopo.
- Regras de engajamento: o que é proibido (ex.: DoS, engenharia social,
  acesso a dados reais de terceiros), limites de taxa, janelas de teste
  permitidas.
- Link para a política pública do programa, se houver.

Garanta que `<workspace_root>/scripts/` contenha os helpers canônicos do
repositório: `bb_append.sh`, `bb_activity.sh`, `bb_lint.py`, `bb_tools.py` e
`bb_timer.py`. Se o workspace ainda não tiver esses arquivos, copie-os da
raiz do repositório; preserve qualquer versão local mais nova e não copie
arquivos de estado de outra campanha.

Registre o escopo. Se o pedido original já solicitar análise/testes e os dados
fornecidos forem suficientes, prossiga nesta mesma chamada e invoque os
subagentes apropriados. Pare após registrar somente quando o usuário tiver
pedido explicitamente apenas a inicialização.
