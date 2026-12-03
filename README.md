# Bug Bounty Pipeline para OpenCode (web + API + mobile + cloud)

Inspirado na arquitetura do [ARTEX](https://github.com/BaaRai/ARTEX) (planner
→ workers → evidência vinculada), adaptado para rodar dentro do
[OpenCode](https://opencode.ai) como agentes/subagentes e comandos
customizados. A diferença da v1 deste pipeline: a cobertura e a qualidade
dos findings agora são auditadas por um **script mecânico**
(`scripts/bb_lint.py`), não só pela promessa do agente de que "testou
tudo". Isso ataca os dois problemas originais — falso positivo no
relatório final, e cobertura que para cedo demais ou "esquece" uma
categoria — de um jeito que não depende só da disciplina do modelo em
seguir o prompt.

## O que mudou da v1 para esta versão

| Antes (v1) | Agora |
| --- | --- |
| Tabelas markdown (`assets.md`, `hypotheses.md`...) | Fonte de verdade em JSONL (`assets.jsonl`, `hypotheses.jsonl`, `candidates.jsonl`, `findings.jsonl`) — append-only, sem corrupção por escrita concorrente, parseável por script |
| "Esgotar recon" = impressão do agente | Checklist mecânico (`STATE/checklist.md`) com item nomeado + log obrigatório em `STATE/activity.log`; `bb_lint.py` barra o avanço se faltar item |
| Só web/API genérico | 4 superfícies: web, API, **mobile** (engenharia reversa estática de APK/IPA) e **cloud** (buckets, subdomain takeover, SSRF de metadados, painéis expostos) |
| "Confirmado" dependia só do verifier se autoavaliar | `bb_lint.py` exige campos obrigatórios + `stability_runs >= 2` nos findings, senão bloqueia |
| Sem detecção de duplicata | `bb_lint.py` aponta hipóteses duplicadas (mesmo ativo+família+técnica) |
| `/bb-status` = o agente resume de cabeça | `/bb-status` e `/bb-lint` rodam o script e mostram o veredito objetivo |
| Finding confirmado sem forma fácil de retestar | Todo finding exige um **PoC reexecutável** em `STATE/pocs/FIND-<id>.<ext>` (`poc_path` obrigatório e o script confere que o arquivo existe de verdade); `/bb-poc` reexecuta para retestar depois de uma correção |

## Estrutura

```
.opencode/
  agents/
    bugbounty.md      # orquestrador: roteia por superfície, usa bb_lint.py como gate
    recon.md           # subagente: web/API/infra
    recon-mobile.md    # subagente: engenharia reversa estática de apps (APK/IPA)
    recon-cloud.md     # subagente: exposição de infraestrutura cloud
    hypothesis.md      # subagente: gera/testa hipóteses por superfície, nunca "confirma"
    verifier.md        # subagente: cético, só ele promove a "confirmado"
    reporter.md        # subagente: só lê findings confirmados
  commands/
    bb-init.md          # /bb-init       -> registra escopo
    bb-recon.md          # /bb-recon      -> recon web/API até esgotar checklist
    bb-mobile.md          # /bb-mobile     -> engenharia reversa de um app em escopo
    bb-cloud.md            # /bb-cloud      -> exposição de infra cloud
    bb-hypothesize.md        # /bb-hypothesize -> testa hipóteses até esgotar
    bb-verify.md               # /bb-verify     -> verificação cética dos candidatos
    bb-report.md                 # /bb-report     -> relatório final só com confirmados
    bb-status.md                   # /bb-status     -> roda o gate e resume
    bb-lint.md                       # /bb-lint       -> só roda o gate, sem delegar nada
    bb-poc.md                          # /bb-poc        -> reexecuta o PoC de um finding (retest)
scripts/
  bb_lint.py       # auditor mecânico: cobertura, duplicatas, campos obrigatórios, estabilidade, PoC
STATE/
  SCOPE.md          # preencha isso primeiro (ou use /bb-init)
  checklist.md       # checklist mecânico por superfície (web/api/mobile/cloud)
  assets.jsonl         # ativos descobertos (fonte de verdade)
  assets.md              # visão legível, GERADA por bb_lint.py — não edite à mão
  hypotheses.jsonl         # ledger de cobertura (fonte de verdade)
  candidates.jsonl           # achados ainda não verificados de forma independente
  findings.jsonl                # só o que foi confirmado de verdade (fonte de verdade)
  findings_summary.md            # visão legível, GERADA por bb_lint.py
  pocs/                             # um PoC reexecutável por finding confirmado (FIND-<id>.<ext>)
  activity.log                     # log cru de cada item de checklist tentado
```

## Como usar

1. Copie `.opencode/`, `STATE/` e `scripts/` para a raiz do projeto onde
   você vai rodar o OpenCode. Precisa de Python 3 disponível no PATH (só
   biblioteca padrão, sem dependências externas).
2. Abra o OpenCode nessa pasta e rode:
   ```
   /bb-init
   ```
   Preencha escopo, apps mobile em escopo, recursos cloud cobertos e
   regras de engajamento. **Nenhum agente testa nada fora de
   `STATE/SCOPE.md`.**
3. Rode `/bb-plan` para gerar `STATE/plan.md` sem executar qualquer teste. Revise o plano.
4. Rode o ciclo por superfície conforme o que o programa cobrir:
   ```
   /bb-recon
   /bb-mobile <pacote/bundle id>   # só se houver app mobile em escopo
   /bb-cloud                        # só se infra cloud for coberta
   /bb-hypothesize
   /bb-verify
   /bb-report
   ```
   Ou peça ao agente `bugbounty` para orquestrar tudo de uma vez: "rode o
   ciclo completo para este escopo".
5. A qualquer momento, `/bb-lint` (ou `/bb-status`) mostra o veredito
   mecânico: o que está pendente, de verdade, sem depender do agente se
   autoavaliar.

Fora do OpenCode, você também pode rodar o auditor manualmente a qualquer
momento:
```
python3 scripts/bb_lint.py
```
Saída `exit=0` = sem pendência bloqueante. `exit=1` = ainda falta algo (o
próprio texto diz o quê).

## Por que isso mira acima de 85 em disciplina/cobertura (não é garantia de desempenho ofensivo)

Importante ser direto sobre o que isto melhora e o que não melhora:

**O que este redesenho resolve de verdade:**
- Falso positivo "escapar" para o relatório: agora é mecanicamente
  impossível um finding entrar em `findings.jsonl` sem os campos
  obrigatórios e sem `stability_runs >= 2` — o `bb_lint.py` barra isso
  independente de o modelo "lembrar" de checar.
- Cobertura "esquecida": o checklist por superfície vira linha de log
  obrigatória; um item pulado sem `n/a: motivo` fica com `checklist_done:
  false` para sempre até alguém registrar a tentativa.
- Duplicação de trabalho (retestar a mesma coisa e inflar número sem
  aumentar cobertura real): detectado automaticamente.
- Mobile e cloud deixam de ser pontos cegos: antes não existiam agentes
  para isso; agora têm checklist e famílias de hipótese próprias.

**O que isso NÃO resolve sozinho** (e por isso não dou um número de
desempenho como se fosse medido em benchmark real):
- A qualidade de cada teste individual ainda depende da capacidade do
  modelo que executa o `recon`/`hypothesis`/`verifier` em cada sessão —
  o script audita *se* algo foi tentado e documentado, não se a técnica
  foi bem executada tecnicamente.
- Engenharia reversa de mobile/binários de verdade exige ferramentas reais
  instaladas (jadx, apktool, frida, etc.) e, para iOS, um ambiente com
  acesso ao binário — isso depende do seu ambiente, não é algo que o
  OpenCode resolve sozinho.
- Nenhum teste automatizado rodou este pipeline contra um programa real
  ainda. O que posso afirmar é que o design fecha lacunas concretas e
  verificáveis (testei o `bb_lint.py` com dados propositalmente
  incompletos e ele barrou corretamente); o resultado prático depende de
  execução real.

## Importante — autorização e limites

Isto automatiza testes de segurança reais contra alvos reais, incluindo
engenharia reversa de apps e sondagem de infraestrutura cloud. Use
**apenas** contra:

- sistemas seus, em laboratório isolado; ou
- programas de bug bounty/disclosure autorizados, dentro do escopo e das
  regras de engajamento publicadas (incluindo, quando aplicável, apps
  mobile e infraestrutura cloud explicitamente cobertos).

Os agentes foram escritos para parar diante de ambiguidade de escopo,
nunca escrever/apagar dado real em recursos cloud expostos, e nunca
executar ação destrutiva — mas a responsabilidade final pela autorização e
pelos limites de cada teste é sua. Revise `STATE/report.md` antes de
qualquer submissão; nada aqui envia nada automaticamente para a plataforma
do programa.


## Agente de plano e skill

Este repositório também inclui o agente `bb-plan`, invocado por `/bb-plan`,
que cria um plano revisável em `STATE/plan.md` sem executar reconhecimento ou
testes. A skill `bugbounty-workflow` documenta o fluxo v2 e pode ser carregada
pelo OpenCode quando relevante. Os agentes usam permissões v2: comandos de
shell pedem aprovação e cada agente só edita os arquivos autorizados em
`STATE/`.

## Instalação global no OpenCode Desktop

Copie `.opencode/agents/` para `~/.config/opencode/agents/`,
`.opencode/commands/` para `~/.config/opencode/commands/` e
`.opencode/skills/` para `~/.config/opencode/skills/`. Para usar os comandos
que chamam `scripts/bb_lint.py`, abra o OpenCode na raiz deste repositório ou
de outro projeto que contenha `scripts/` e `STATE/`.
