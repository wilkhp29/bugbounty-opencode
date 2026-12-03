---
description: Cria/atualiza STATE/SCOPE.md com o escopo e regras de engajamento do programa antes de iniciar qualquer teste.
agent: bugbounty
---

Preciso registrar o escopo de um programa de bug bounty antes de qualquer
teste. Dados fornecidos pelo usuário (se vazio, pergunte um a um antes de
escrever o arquivo):

$ARGUMENTS

Crie ou atualize `STATE/SCOPE.md` com, no mínimo:

- Nome do programa e plataforma (HackerOne, Bugcrowd, privado, etc.).
- Domínios/IPs/apps explicitamente dentro do escopo.
- O que está explicitamente fora de escopo.
- Regras de engajamento: o que é proibido (ex.: DoS, engenharia social,
  acesso a dados reais de terceiros), limites de taxa, janelas de teste
  permitidas.
- Link para a política pública do programa, se houver.

Não prossiga para recon nesta mesma chamada — apenas confirme o escopo
registrado e pergunte se o usuário quer iniciar `/bb-recon` em seguida.
