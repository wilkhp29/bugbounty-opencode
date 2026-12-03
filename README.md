# Bug Bounty Pipeline para OpenCode

Inspirado na arquitetura do [ARTEX](https://github.com/BaaRai/ARTEX) (planner
→ workers → evidência vinculada), mas adaptado para rodar dentro do
[OpenCode](https://opencode.ai) como agentes/subagentes e comandos
customizados, sem banco de dados: o estado vive em arquivos markdown dentro
de `STATE/`.

A ideia central do ARTEX que este setup reproduz é separar **quem explora**
de **quem confirma**: um agente nunca é juiz da própria descoberta. Isso
ataca diretamente os dois problemas que você descreveu — falsos positivos
no relatório final, e cobertura que para cedo demais.

## Como está organizado

```
.opencode/
  agents/
    bugbounty.md     # orquestrador principal (primary agent)
    recon.md          # subagente: só mapeia superfície, nunca testa vuln
    hypothesis.md     # subagente: gera e testa hipóteses, nunca "confirma"
    verifier.md       # subagente: cético, só ele promove a "confirmado"
    reporter.md       # subagente: só lê findings confirmados
  commands/
    bb-init.md         # /bb-init  -> registra escopo
    bb-recon.md         # /bb-recon -> roda recon até esgotar
    bb-hypothesize.md  # /bb-hypothesize -> testa hipóteses até esgotar
    bb-verify.md        # /bb-verify -> verificação cética dos candidatos
    bb-report.md         # /bb-report -> relatório final só com confirmados
    bb-status.md         # /bb-status -> raio-x da cobertura atual
    bb-plan.md           # /bb-plan -> plano revisável sem executar testes
  skills/
    bugbounty-workflow/SKILL.md # fluxo reutilizável da campanha
STATE/
  SCOPE.md        # preencha isso primeiro (ou use /bb-init)
  assets.md        # ativos descobertos pelo recon
  hypotheses.md    # ledger de cobertura: toda hipótese testada, com status
  candidates.md    # achados ainda não verificados de forma independente
  findings.md      # só o que foi confirmado de verdade
  ruled-out.md     # histórico do que foi descartado e por quê
  activity.log     # log cru de cada rodada
```

## Como usar

1. Para instalar os agentes e comandos globalmente, copie `.opencode/agents/`
   para `~/.config/opencode/agents/`, `.opencode/commands/` para
   `~/.config/opencode/commands/` e `.opencode/skills/` para
   `~/.config/opencode/skills/`. Para conduzir uma campanha, abra o OpenCode
   na pasta deste repositório ou copie `STATE/` para a raiz do projeto-alvo.
2. Abra o OpenCode nessa pasta e rode:
   ```
   /bb-init
   ```
   Preencha escopo, regras de engajamento e o que é proibido. **Nenhum
   agente testa nada fora do que estiver em `STATE/SCOPE.md`.**
3. Rode o ciclo, na ordem (ou deixe o agente `bugbounty` orquestrar tudo
   de uma vez, pedindo "rode o ciclo completo"):
   ```
   /bb-recon
   /bb-hypothesize
   /bb-verify
   /bb-report
   ```
4. A qualquer momento, `/bb-status` mostra o que já foi coberto e o que
   ainda está pendente — útil justamente para o problema de "às vezes
   deixo passar alguma coisa": a tabela em `STATE/hypotheses.md` só é
   considerada completa quando não sobra nenhuma linha "não testado".

## Por que isso reduz falsos positivos

- `hypothesis` só pode marcar algo como **candidato**, nunca confirmado.
- `verifier` reproduz tudo **do zero, de forma independente**, procura
  explicações benignas antes de aceitar, exige estabilidade (repete o
  teste) e só então promove para `findings.md`.
- `reporter` só enxerga `findings.md` — candidatos e hipóteses não
  verificadas nunca entram no relatório final (ficam só no apêndice de
  cobertura, claramente rotulados como não confirmados).

## Por que isso ajuda a não "deixar passar"

- `recon` só considera o mapeamento completo quando uma rodada inteira não
  traz ativo novo, usando no mínimo duas fontes/técnicas independentes por
  camada — não para na primeira ferramenta que funcionou.
- `hypothesis` trabalha contra uma lista fixa de famílias de vulnerabilidade
  por ativo/endpoint, e cada uma precisa de um status final explícito
  (descartado com motivo, ou candidato) — não dá pra "esquecer" uma
  categoria em silêncio, porque ela fica visível como pendência em
  `STATE/hypotheses.md`.
- `bugbounty` (orquestrador) recusa declarar cobertura completa enquanto
  existir pendência nesse ledger.

## Compatibilidade com a versão do OpenCode

Este setup usa a sintaxe de frontmatter "V1" (`permission:` como mapa de
`allow`/`ask`/`deny` por ação). Se a sua instalação já estiver na linha V2
dos docs do OpenCode, troque `permission:` por `permissions:` em formato de
lista de regras (`action`/`resource`/`effect`), conforme a documentação
atual em `opencode.ai/docs/agents`. A lógica e os prompts continuam os
mesmos — só a sintaxe de permissão muda.

## Importante — autorização e limites

Isto automatiza testes de segurança reais contra alvos reais. Use **apenas**
contra:

- sistemas seus, em laboratório isolado; ou
- programas de bug bounty/disclosure autorizados, dentro do escopo e das
  regras de engajamento publicadas.

Os agentes foram escritos para parar diante de ambiguidade de escopo e para
nunca executar ações destrutivas, mas a responsabilidade final pela
autorização e pelos limites de cada teste é sua. Revise `STATE/report.md`
antes de qualquer submissão — nada aqui envia nada automaticamente para a
plataforma do programa.
