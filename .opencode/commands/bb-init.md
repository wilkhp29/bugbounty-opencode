---
description: Cria/atualiza STATE/SCOPE.md com o escopo e regras de engajamento do programa antes de iniciar qualquer teste.
agent: bugbounty
---

Leia a conversa, anexos, `STATE/SCOPE.md` e arquivos do projeto antes de
perguntar. Infira automaticamente `bug_bounty` ou `pentest` quando o contexto
permitir; o usuário não precisa escolher um modo. Reutilize todos os dados já
fornecidos e faça no máximo uma pergunta agrupada pelos campos essenciais que
realmente faltarem. Não pergunte por formato de flag ou serviços opcionais.

$ARGUMENTS

Crie ou atualize `STATE/SCOPE.md` com, no mínimo:

- Nome do programa e plataforma (HackerOne, Bugcrowd, privado, etc.).
- Domínios/IPs/apps explicitamente dentro do escopo.
- O que está explicitamente fora de escopo.
- Regras de engajamento: o que é proibido (ex.: DoS, engenharia social,
  acesso a dados reais de terceiros), limites de taxa, janelas de teste
  permitidas.
- Link para a política pública do programa, se houver.

Registre o escopo. Se o pedido original já solicitar análise/testes e os dados
fornecidos forem suficientes, prossiga nesta mesma chamada e invoque os
subagentes apropriados. Pare após registrar somente quando o usuário tiver
pedido explicitamente apenas a inicialização.
