---
name: Bug Bounty Workflow
description: Use whenever the user asks about a CTF, bug bounty, pentest, security challenge, or authorized security assessment. Infer the mode from the conversation and supplied files, reuse information already given, route to the matching agent, and carry out the requested workflow.
---

# Workspace isolado por programa

Cada campanha/execução usa um workspace exclusivo em
`programs/<program_slug>/<run_id>/`, com `STATE/SCOPE.md`, ledgers, PoCs e
relatórios dentro dessa pasta. Use um `run_id` diferente para execuções
simultâneas, inclusive do mesmo programa; retome uma execução usando seu
`run_id` existente. Dany deve passar o caminho absoluto desse workspace e do
`SCOPE.md` a todos os subagentes. Nunca use ou sobrescreva `STATE/SCOPE.md`
na raiz compartilhada do repositório como estado de campanha.

# Fluxo

Use esta skill automatically when the request concerns CTF, bug bounty, pentest, or an authorized security assessment. A target and objective in natural language are enough to start; do not require a manual skill invocation, separate mode-selection step, or repeated intake.

- First inspect the current request, earlier messages, attachments, workspace
  files, and existing `STATE/` records. Reuse all information already present;
  never ask the user to repeat it. Create or update `programs/<program_slug>/<run_id>/STATE/SCOPE.md` from the
  target and objective provided; mark unknown optional fields as unknown and
  proceed with safe work instead of blocking on a complete intake form.
- Infer `ctf` when the objective is to solve challenges; infer `pentest` when
  the user asks for a security assessment; infer `bug_bounty` from a bounty
  program or disclosure context. The user’s explicit classification takes precedence:
  if they explicitly name a mode, follow it. Otherwise use CTF for challenge
  completion and pentest for an application-wide assessment. Do not use external search engines.
  Never ask the user to select a mode.
  Record the inferred mode and a short reason in that run’s `STATE/SCOPE.md`. If context is
  inconclusive, use the strongest available clues, record low confidence, and
  continue with passive or otherwise safe steps.
- Route CTF, bug bounty, and pentest requests through `dany`, the single
  security entry point. Dany infers the mode from the supplied target, objective,
  challenge files, and existing context; for CTF it calls `ctf-solver`, and for
  bug bounty/pentest it calls the relevant recon, hypothesis, verifier, and
  reporter subagents. The supplied target defines the boundary. Discover CTF
  services and flag format from the challenge rather than asking for alternate
  ports/files or a flag regex. Never scan adjacent networks or the hosting
  platform.
- Ask at most one concise, combined clarification only when the target or
  authorization boundary is genuinely missing and that blocks safe progress.
  Do not ask for mode, flag format, port, file, or details that can be inferred
  from the supplied target, objective, challenge artifact, or passive discovery.
  Never repeat a question already answered. A missing CTF flag format is not a
  blocker; infer it from challenge content or output.
- Continue through the requested work in this turn when enough information is
  available. Do not stop after writing the run-scoped `STATE/SCOPE.md` or `STATE/plan.md`
  unless the user asked only to initialize or plan.

- Read `STATE/SCOPE.md` before active testing and stay within explicit
  authorization. For an explicitly supplied CTF host, keep discovery limited
  to that single host, use conservative non-destructive checks, and avoid DoS
  or credential brute force.
- Bug bounty and pentest: after recording the isolated scope, start direct
  recon on the exact allowlisted assets, then run hypotheses, independent
  verification, and reporting. Do not call search engines or discover
  additional hosts.
  Web/API recon includes static analysis of in-scope client bundles, same-origin
  source maps, manifests, and locally supplied source. Static clues are
  hypotheses only; the verifier must reproduce impact against the authorized
  target.
- Pentest: verify the authorization and exact target before active tests. For a
  vendor-provided public demo, rely only on the vendor's official testing
  instructions, record the sanctioned URL and test credentials, and keep
  testing non-destructive and within that host. For internal network testing,
  require authorized ranges and stop before crossing them.
- CTF: use the supplied challenge files/service; do not test the CTF platform
  or neighboring infrastructure.
- Use os JSONL como fonte de verdade e o checklist/activity log como registros.
  Candidatos não são findings confirmados; guarde PoCs sem credenciais reais.
- Shell pede aprovação no OpenCode. O relatório final fica para revisão humana;
  nunca submeta nem contate programas automaticamente.

## Runtime Dany: modos e confirmação ativa

O runtime `dany-runtime` aceita `--mode bug-bounty` (alias `bugbounty`), `--mode pentest`,
`--mode lab`, `--mode ctf` e `--mode production`. Em `bug-bounty` e `pentest` o
`active_probing` vem habilitado por padrão; em `lab`/`ctf` exige `--active-probing`.
`production` nunca permite probing ativo. O probing ativo usa confirmação determinística
e só é permitido dentro do escopo já registrado no manifesto:
- SQLi com extração de dados (versão/usuário do banco) via `verify-class <campanha> <hipótese> sqli`;
- upload com verificação de execução e reverse shell controlado via `verify-class <campanha> <hipótese> upload` / `reverse-shell` (callback em `DANY_LSHELL_HOST`/`DANY_LSHELL_PORT`);
- login com credenciais descobertas via `login-test` (`DANY_LOGIN_SECRET` evita expor no CLI).
O circuit breaker pausa a campanha após N respostas 5xx consecutivas (default 5, ajustável em `init`/`set-policy`); use `reset-circuit-breaker` após confirmar que o alvo estabilizou. Não habilite probing ativo fora de contexto autorizado e nunca rode mutação em `production`.

## Recon direto

Dany não chama agentes de busca. Quando Google OSINT for solicitado, faça
somente as consultas passivas e limitadas descritas acima; fora disso, o recon
começa nos ativos do allowlist e nos arquivos fornecidos pelo usuário. URLs
externas encontradas no alvo não são visitadas nem adicionadas ao escopo.

Use por padrão o perfil de baixo ruído: primeiro uma passada passiva, leitura
dos HTML/headers e análise local dos assets estáticos da mesma origem, com
deduplicação/cache e cada artefato baixado no máximo uma vez por execução.
Conclua essa etapa antes de hipóteses dinâmicas. Em seguida, agrupe por
endpoint/causa-raiz e faça apenas provas direcionadas, uma requisição por vez,
no máximo 3 req/s por origem (ou limite mais restritivo do programa), sem
wordlists, fuzzing ou scanners automáticos por padrão. Cada request deve
responder uma pergunta concreta; não repita o recon sem motivo registrado.
Registre contagem aproximada e motivo, sem cookies, tokens, corpos completos
ou dados pessoais.

O checklist registra avaliação, não cobertura observada. Em cada linha,
`blocked: motivo` significa que a tentativa foi impedida por 403/WAF,
indisponibilidade ou limite; `n/a: structurally_not_applicable: motivo` é
somente para itens incompatíveis com a arquitetura. Nunca use `n/a` genérico
para mascarar bloqueio. Reporte separadamente tentativas, evidência observada,
itens estruturalmente inaplicáveis e bloqueios; cobertura observada não pode
ser 100% enquanto houver bloqueios relevantes. Faça recon em cada origem
explicitamente permitida, sem deixar que a trava de origem reduza uma lista
multi-host do escopo.

## Paralelismo da Dany

Em campanhas autorizadas, a Dany usa subagentes novos por etapa: `dany-recon` sintetiza Recon, `dany-map` faz RE-first e mapa, até três `dany-hypotheses` tratam faixas disjuntas de evidência, `dany-proof-review` revisa provas sanitizadas e `dany-report` redige o relatório. A Dany mantém escopo, chamadas ao alvo, autenticação e reprodução sob seu controle serial. Não reutilize a conversa de um subagente em outra etapa. Cada subagente grava detalhes no STATE da campanha e devolve apenas o caminho de um handoff JSON curto, validado com `scripts/dany_handoff.py`. A Dany deduplica candidatos por causa-raiz. Cada PoC deve ser reproduzido antes de contar o finding. Para checklist, usar `scripts/bb_activity.sh` com o texto literal do item; nunca marcar cobertura sem evidência.

Trate cada handoff validado como evento: processe a lane concluída enquanto as outras continuam. Não envie respostas completas de subagentes ao contexto principal. Para cada candidato único, a Dany faz a validação autorizada, registra a observação mínima e pode solicitar revisão independente a um `dany-proof-review` novo. Faça requests ao alvo serialmente.

Contrato de handoff (validado por `scripts/dany_handoff.py <campanha> <phase> [--batch N]`): arquivo `STATE/handoffs/<phase>[-<batch>].json` com exatamente `phase`, `status` (`complete|partial|blocked`), `artifacts` (≤8 caminhos `STATE/...` existentes), `counts` (≤8 inteiros ≥0), `blocker` (vazio ou código `[a-z0-9_:-]{1,80}`, obrigatório se `blocked`) e `next` (`validation|map|hypotheses|proof-review|report|done|""`). O subagente devolve apenas o caminho; se o validador retornar `invalid`, a Dany devolve o erro ao agente e pede correção, sem seguir com handoff inválido.

Escala visual de severidade (saída do runtime e relatório): 🩸 CRÍTICO (RCE/reverse-shell, SQLi com leitura de dados), 🔴 ALTO (auth-bypass, BOLA/IDOR, mass-assignment, upload, SSRF, OTP replay), 🟠 MÉDIO (XSS, open-redirect, info-leak, CSRF), 🟡 BAIXO (demais). Confirmação crítica imprime `🩸🩸🩸 ALERTA CRÍTICO 🩸🩸🩸`. Ícone/emoji não altera status nem severidade registrada; nunca promova candidato a confirmado no relatório.

Antes de cada lançamento concorrente, reserve IDs pelo helper
`BB_STATE_DIR="$state_dir" python3 "$repo_root/scripts/bb_reserve_ids.py" --lane <AUTH|BL|EXP> --hypotheses <n> --candidates <n>` e passe IDs explícitos a cada agente. Nunca deixe os agentes inventarem IDs. Use caminhos absolutos ou mude explicitamente para a raiz do repositório antes de chamar scripts; confirme exit code e arquivo esperado após cada escrita.

## Memória RAG genérica da Dany (Turso Cloud)

Quando `rag/` estiver instalado, Ollama local e Turso disponíveis, consulte `scripts/dany-rag.sh query --text "<superfície, classe e sinal técnico>"` antes das hipóteses (ou `~/.config/opencode/scripts/dany-rag.sh` fora do pacote). A RAG é global e guarda somente padrões reutilizáveis: reconhecimento, controles contra falso positivo e passos seguros. Nunca grave nome de alvo/programa/produto, versão, domínio, IP, URL, endpoint/caminho, parâmetros específicos, IDs de findings/assets/candidates, referência de fonte, dados brutos, cookies/tokens, PII ou segredos. Nunca use memória como prova; valide cada hipótese no escopo atual e por verifier independente. Após veredito terminal, ingira só um padrão genérico `PATTERN-*` conforme `rag/README.md`, sem provenance do alvo. A tabela legada `dany_memory` contém memórias vinculadas a alvos: `legacy-audit` mostra apenas a contagem; `purge-legacy --confirm` exige autorização explícita porque apaga permanentemente a tabela antiga. Se Turso/Ollama estiver indisponível, registre a limitação e siga sem bloquear a campanha.

Execute a consulta de RAG antes das hipóteses sem pipeline que oculte exit code. Registre se funcionou e quantos padrões retornou; não declare sucesso apenas porque houve texto no stdout. Prova de vulnerabilidade continua vindo do verifier.

Uma linha `verified` ou lint exit 0 não basta para pontuar. A fronteira quebrada e o impacto têm de estar nos dados observados. Não conte headers ausentes, framing teórico sem ação sensível, rota pública de `robots.txt`, conteúdo de catálogo público ou erros sem impacto demonstrado. Não edite evidência pós-verificação para fazer lint passar; se faltar evidência, mantenha estado não terminal/rejeitado e descreva a limitação.
