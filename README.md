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

## Novo: um harness, três modos (bug bounty / pentest / CTF)

Em vez de três ferramentas separadas, o mesmo método (escopo → checklist
mecânico → hipóteses priorizadas → verificação cética → PoC → relatório)
infere o modo pelo pedido, conversa e arquivos. Não é preciso preencher
`Modo da campanha` nem iniciar várias skills manualmente:

- **`bug_bounty`** (o que já existia): `recon`/`recon-mobile`/
  `recon-cloud` + `hypothesis` (famílias web/api/mobile/cloud) +
  `verifier` + `reporter` no formato de finding por severidade.
- **`pentest`**: adiciona o subagente `recon-internal` (rede/Active
  Directory — descoberta de host, SMB/LDAP, Kerberoasting, coleta de
  grafo de AD, movimento lateral e escalação de privilégio, tudo com
  cautelas extras: checar lockout antes de spray de senha, nunca usar
  credencial além do necessário) e a família de hipótese `internal`. O
  `reporter` ganha uma seção extra de **"caminho de ataque" (kill
  chain)** em linguagem de risco de negócio, montada a partir do campo
  `attack_path` de cada finding — isso é o que faltava para não ser só
  "uma lista de findings soltos".
  Comandos: `/bb-internal`.
- **`ctf`**: um agente dedicado, `ctf-solver`, com um loop mais curto
  (sem recon de superfície inteira — o alvo é um desafio único) cobrindo
  pwn (proteções do binário, ROP, format string), crypto (identificação
  de esquema fraco), web (reaproveita as famílias normais) e
  forensics/stego. O "finding" aqui é a flag capturada, e o PoC **é** o
  exploit/script que a gera — mesma disciplina de reprodução do zero e
  estabilidade, só que sem CVSS/severidade. Se uma hipótese falhar, o agente
  registra o resultado e tenta a próxima hipótese priorizada. Informe o alvo
  ou anexe o desafio em linguagem natural; o formato da flag é descoberto
  durante a análise. `/bb-ctf-init` e `/bb-ctf-solve` seguem disponíveis como
  comandos opcionais.

## Novo: ciclo automático de ponta a ponta

```
/bb-auto
```
Roda tools → recon (web/mobile/cloud conforme escopo) → hipóteses por
partição → verificação serial com PoC → relatório, parando só quando o
gate mecânico (`bb_lint.py`) ficar limpo ou quando precisar de uma decisão
sua (ambiguidade de escopo, ação destrutiva, ou duas rodadas seguidas sem
progresso). Ainda assim, `/bb-status` continua funcionando a qualquer
momento para ver onde está.

## Delegação e retomada

Os subagentes do OpenCode V2 rodam em segundo plano. O orquestrador chama um
de cada vez com `agent`, `description` e `prompt`, registra o `sessionID` e
retoma a sessão existente quando necessário. Ele não aguarda com comandos
shell repetidos nem lança verificadores duplicados. Os JSONL continuam
append-only, e o linter bloqueia candidatos sem estado terminal, referências
de checklist sem log e findings sem candidato verificado.

Quando o escopo pede um benchmark/scoreboard, `STATE/benchmark_matrix.jsonl`
registra o catálogo completo, cada item e a classificação. Para um catálogo
anunciado com contagem conhecida, o linter exige que a matriz tenha a mesma
quantidade de itens; tarefas não relacionadas a vulnerabilidades ficam
marcadas como não aplicáveis com justificativa.

## Novo: mapeamento de ferramentas (pensado para Kali)

```
/bb-tools
```
roda `scripts/bb_tools.py`, que confere (`which`) um catálogo de ~80
ferramentas comuns de Kali por categoria (recon web/DNS, fuzzing, scanners,
injeção, mobile Android/iOS, cloud, rede/infra, senha/credencial,
reversing de binário, wireless) e grava o resultado em `STATE/tools.md`.
Todos os agentes de recon/hipótese foram instruídos a consultar esse
arquivo antes de escolher ferramenta — e, mais importante, **o catálogo
não é uma lista fechada**: qualquer agente pode rodar `which <algo>` para
testar qualquer outra ferramenta instalada no seu Kali e usá-la livremente,
mesmo que não esteja catalogada.

## O que mudou da v1 para esta versão

| Antes (v1) | Agora |
| --- | --- |
| Tabelas markdown (`assets.md`, `hypotheses.md`...) | Fonte de verdade em JSONL (`assets.jsonl`, `hypotheses.jsonl`, `candidates.jsonl`, `findings.jsonl`) — append-only, sem corrupção por escrita concorrente, parseável por script |
| "Esgotar recon" = impressão do agente | Checklist mecânico (`STATE/checklist.md`) com item nomeado + log obrigatório em `STATE/activity.log`; `bb_lint.py` barra o avanço se faltar item |
| Só web/API genérico | 4 superfícies: web, API, **mobile** (engenharia reversa estática de APK/IPA) e **cloud** (buckets, subdomain takeover, SSRF de metadados, painéis expostos) |
| "Confirmado" dependia só do verifier se autoavaliar | `bb_lint.py` exige campos obrigatórios + `stability_runs >= 2` nos findings, senão bloqueia |
| Verificadores seriais atrasavam o ciclo e candidatos redundantes consumiam a janela | até 3 verificadores em paralelo para causas distintas; hipótese priorizada uma rodada por vez, com teto agregado de 6 candidatos |
| Informação pública podia virar falso positivo de controle de acesso | verifier precisa provar dado confidencial ou ação protegida; versão/build pública não basta |
| Sem detecção de duplicata | `bb_lint.py` aponta hipóteses duplicadas (mesmo ativo+família+técnica) |
| `/bb-status` = o agente resume de cabeça | `/bb-status` e `/bb-lint` rodam o script e mostram o veredito objetivo |
| Finding confirmado sem forma fácil de retestar | Todo finding exige um **PoC reexecutável** em `STATE/pocs/FIND-<id>.<ext>` (`poc_path` obrigatório e o script confere que o arquivo existe de verdade); `/bb-poc` reexecuta para retestar depois de uma correção |

## Workspaces de campanha isolados

Não use o `STATE/` da raiz do pacote como estado compartilhado de campanha.
Dany cria um diretório por programa e por execução, por exemplo
`programs/acme/2026-12-03T1814Z/STATE/SCOPE.md`. Cada execução simultânea
(inclusive duas do mesmo programa) recebe um `run_id` próprio. Todos os JSONL,
PoCs, arquivos temporários e relatórios ficam nesse mesmo diretório. A Dany
passa o caminho exato aos subagentes, e esses agentes não podem recorrer ao
`STATE/` global quando o caminho estiver ausente.

## Recon direto

Dany inicia pelo escopo e recon dos ativos explicitamente autorizados; não
não chama buscadores e não amplia o escopo por links
externos. A análise de bundles, source maps e arquivos locais continua como
fonte de hipóteses, sujeitas a verificação independente.

## Estrutura

```
.opencode/
  agents/
    dany.md           # agente principal: infere o modo a partir do alvo e objetivo; orquestra: roteia por superfície/modo, usa bb_lint.py como gate
    recon.md           # subagente: web/API/infra
    recon-mobile.md    # subagente: engenharia reversa estática de apps (APK/IPA)
    recon-cloud.md     # subagente: exposição de infraestrutura cloud
    recon-internal.md  # subagente: rede interna/Active Directory (modo pentest)
    hypothesis.md      # subagente: gera/testa hipóteses por superfície, nunca "confirma"
    verifier.md        # subagente: cético, só ele promove a "confirmado", gera PoC
    reporter.md        # subagente: só lê findings confirmados, formato por modo
    ctf-solver.md      # agente primário do modo CTF: loop curto, exploit = PoC = flag
  skills/
  commands/
    bb-init.md          # /bb-init       -> registra escopo
    bb-recon.md          # /bb-recon      -> recon web/API até esgotar checklist
    bb-mobile.md          # /bb-mobile     -> engenharia reversa de um app em escopo
    bb-cloud.md            # /bb-cloud      -> exposição de infra cloud
    bb-internal.md          # /bb-internal   -> recon de rede/AD (modo pentest)
    bb-hypothesize.md        # /bb-hypothesize -> testa hipóteses até esgotar
    bb-verify.md               # /bb-verify     -> verificação cética dos candidatos
    bb-report.md                 # /bb-report     -> relatório final (formato por modo)
    bb-status.md                   # /bb-status     -> roda o gate e resume
    bb-lint.md                       # /bb-lint       -> só roda o gate, sem delegar nada
    bb-poc.md                          # /bb-poc        -> reexecuta o PoC de um finding (retest)
    bb-tools.md                          # /bb-tools      -> mapeia ferramentas disponíveis (Kali)
    bb-auto.md                             # /bb-auto       -> ciclo inteiro automático (bug bounty/pentest)
    bb-ctf-init.md                           # /bb-ctf-init   -> registra um desafio de CTF
    bb-ctf-solve.md                            # /bb-ctf-solve  -> resolve o desafio registrado
scripts/
  bb_lint.py       # auditor mecânico: cobertura, duplicatas, campos obrigatórios, estabilidade, PoC
  bb_append.sh      # append atômico (flock) em .jsonl — usado por todos os agentes
  bb_tools.py        # mapeia ferramentas de segurança disponíveis -> STATE/tools.md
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
3. Rode o ciclo por superfície conforme o que o programa cobrir:
   ```
   /bb-recon
   /bb-mobile <pacote/bundle id>   # só se houver app mobile em escopo
   /bb-cloud                        # só se infra cloud for coberta
   /bb-hypothesize
   /bb-verify
   /bb-report
   ```
   Ou peça ao agente `dany` para orquestrar tudo de uma vez: "rode o
   ciclo completo para este escopo".
4. A qualquer momento, `/bb-lint` (ou `/bb-status`) mostra o veredito
   mecânico: o que está pendente, de verdade, sem depender do agente se
   autoavaliar.

Fora do OpenCode, você também pode rodar o auditor manualmente a qualquer
momento:
```
python3 scripts/bb_lint.py
```
Saída `exit=0` = sem pendência bloqueante. `exit=1` = ainda falta algo (o
próprio texto diz o quê).

## Avaliação honesta (bug bounty / pentest / CTF) depois desta rodada de melhorias

Com `recon-internal`, `ctf-solver`, as famílias de hipótese `internal`/
`ctf`, o campo `attack_path` (kill chain) e o relatório adaptado por modo,
as três lacunas que mais derrubavam a nota anterior (falta de AD/rede
interna, falta de qualquer coisa para CTF, relatório genérico demais para
pentest) foram endereçadas estruturalmente. Ainda assim, sigo sem dar um
número como se fosse medido em benchmark real — nenhuma dessas mudanças
rodou contra um alvo/desafio de verdade ainda. O que posso afirmar com
confiança, porque testei o mecanismo em si:
- o gate (`bb_lint.py`) continua bloqueando finding incompleto/sem PoC
  também para `internal` e `ctf` (mesmos campos obrigatórios);
- a escrita concorrente (`bb_append.sh` + fold por id) segue segura
  independente do modo;
- o catálogo de ferramentas (`bb_tools.py`) agora cobre AD
  (crackmapexec/bloodhound/impacket), pwn (checksec/ropper/ROPgadget) e
  forense (volatility/binwalk/steghide) além do que já tinha.

O que ainda limita a nota, no mesmo sentido do que eu disse antes: a
estrutura garante que nada seja esquecido/inventado, mas a qualidade de
cada exploit/ataque individual (um ROP chain certo, um ataque de cripto
certo, um caminho de AD certo) ainda depende da capacidade do modelo que
executa naquela sessão — isso nenhum redesenho de harness resolve sozinho.
Dito isso, a diferença estrutural entre "não ter nada para AD/CTF" e "ter
checklist, família de hipótese, agente dedicado e formato de relatório
próprio" é grande o suficiente para eu esperar os três cenários numa faixa
parecida de disciplina agora (diferente de antes, onde pentest e CTF
ficavam bem atrás de bug bounty só por ausência de cobertura estrutural).

## Por que isso mira em disciplina/cobertura alta nos três modos (não é garantia de desempenho ofensivo)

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


## Instalação global no OpenCode Desktop

Copie `.opencode/agents/` para `~/.config/opencode/agents/`,
`.opencode/commands/` para `~/.config/opencode/commands/` e
`.opencode/skills/` para `~/.config/opencode/skills/`. Para usar comandos que
chamam `scripts/` e `STATE/`, abra o OpenCode na raiz deste repositório ou de
um projeto que contenha esses diretórios. O agente `/bb-plan` e a skill
`bugbounty-workflow` foram mantidos da instalação anterior.

Consulte `PERFORMANCE_ASSESSMENT.md` para a avaliação qualitativa desta versão.

## Scorecard OWASP Juice Shop

Para baterias Juice Shop, use `python3 scripts/bb_juice_scoreboard.py --target http://127.0.0.1:<porta>` para ler o catálogo e o progresso oficial. O script só aceita loopback, não segue redirects e não altera estado. A nota é desafios ativos resolvidos / desafios ativos; não é a pontuação de findings nem a saída do linter de bug bounty. `--hints` inclui dicas do próprio laboratório. Mantenha a divisão do pool: três agentes levantam hipóteses em faixas disjuntas e três verificadores reproduzem/confirmam candidatos.

## Memória RAG local em Rust

O componente opcional `rag/` usa ChromaDB para vetores e Ollama local para embeddings. Instruções de instalação, esquema seguro de ingestão e comandos estão em [rag/README.md](rag/README.md). Dany consulta memória por programa antes de gerar hipóteses e só ingere resultados terminais do verifier após remover dados sensíveis.

## CI do GitHub para a RAG

O workflow `.github/workflows/ci.yml` executa `cargo check`, os testes Rust e o teste integrado contra serviços ChromaDB/Ollama descartáveis em cada PR e push para `main`. O teste verifica recuperação por paráfrase, persistência entre processos, isolamento por programa e rejeição de registros com segredos. Após um push bem-sucedido em `main`, o workflow publica o binário Rust como artifact temporário do GitHub Actions (14 dias); não faz deploy automático de dados ou serviços.

Para reproduzir o teste integrado localmente após iniciar ChromaDB e Ollama:

```sh
cargo test --locked --manifest-path rag/Cargo.toml
cargo build --locked --release --manifest-path rag/Cargo.toml
python3 scripts/test_rag_ci.py
```
