# Self-audit map — bugbounty-opencode (Fase 0)

Data da auditoria: 2026-12-27. Escopo desta run: auditoria de harness + patches P0;
sem tráfego ativo contra http://localhost:3000.

## Arquivos-chave (arquivo → responsabilidade → gap observado)

> **Run de wiring (2026-12-27, tarde):** `bb_browse_gate.py` agora é o caminho
> obrigatório antes de qualquer browse_* (instrução no system prompt do agente +
> envelope gate→browse→store_blob). `request_logger.py` foi plugado no gate:
> cada dispatch que passa pelo gate grava linha em `STATE/request_log.csv`
> (deliberate vs automatic). `bb_reserve_ids.py` ganha `{path, sha256, mode}`
> de confirmação. Ver `STATE/wiring-test.md` para o teste comportamental.

| Arquivo | Responsabilidade | Gap observado no código |
|---|---|---|
| `~/.config/opencode/opencode.json` (fora do repo) | Config OpenCode: agente padrão `Dany`, MCP servers `browse`, `caido`, `cve-now` | Não há wrapper local de `browse_eval`/`browse_network`/`browse_tabs` em lugar nenhum do projeto (grep por `browse_eval|browse_network|browse_tabs` = 0 hits no repo). As tools são chamadas cruas via Code Mode; nenhum guard de escopo/dedup/blob corre nelas. |
| `~/.config/opencode/agents/Dany.md` | System prompt do agente (operação, stop conditions, fluxo de avaliação, gates de ledger) | Instruções boas, mas enforcement fica no prompt: não há ferramenta que verifique URL em `browse.navigate`/`eval`, nem repeat guard. "prompt-only" para tudo que é guard. |
| `scripts/bb_reserve_ids.py` (linhas 46-110) | Reserva IDs estáveis por lane (AUTH/BL/EXP), persiste JSON em `STATE/reservations/<lane>.json` com chmod 0600 + read-back verification | Existe e funciona; mas só cobre IDs de hipóteses/candidatos; não persiste o ledger de superfície nem o session-cache. Sem hash de confirmação (só flag booleano `persisted`). |
| `scripts/request_logger.py` (linhas 31-104) | Logger CSV de requisições com colunas timestamp_utc/method/route/status/kind/note; separa deliberate vs automatic; `--validate` sintético | Existe e passa validação sintética (rodado nesta run: status ok), mas **não está plugado em nenhuma tool** — grep mostra que nada o importa. Nenhuma campanha tem `request_log.csv` (find = 0). khealth usou `requests.jsonl` ad hoc (schema próprio, sem sha256/ref, sem separação deliberada/automática). |
| `dany/src/main.rs` (linhas 392-470: `origin_for`, `dispatch`) | Runtime Rust: manifesto de escopo, origem same-origin, circuit breaker, principals com identidade verificada | Enforcement só no dispatch HTTP do Rust. Browser (`browse_*`) bypassa esse gate por completo — o browser é o caminho dominante no OpenCode Desktop e não passa por `origin_for`. |
| `dany/src/recon.rs` (linhas 9-58: `collect_static`) | Fetch passivo de raiz + assets same-origin (JS/CSS), sem redirect, dedup | Não persiste os bytes em `STATE/artifacts/` — só extrai strings de rota/sinais e descarta o conteúdo. Sem download-once real (re-execução baixa de novo). |
| `offensive/http.py` + `offensive/store.py` | Cliente HTTP Python com escopo estrito de origem, BudgetExceeded, contador no ponto de despacho, SQLite | Só vale para a suíte `offensive/` (CLI dedicada). Não cobre o caminho browser nem o caminho principal Dany.md. |
| `campaigns/khealth/20261227-h1/STATE/` | Exemplo real de STATE: ids_AUTH/BL/EXP.json, map_cells.jsonl (57 linhas), requests.jsonl (357 linhas), tmp/pages/app_chunks (bundles JS baixados) | Bom: download-once dos bundles aconteceu na prática. Gap: requests.jsonl sem sha256 de resposta, sem kind deliberada/automática; sem chmod 0600 garantido (arquivos de ids sem verificação de mode); sem blob store (conteúdo inline nos handoffs/evidence JSON). |
| `campaigns/hypehost-com-br/STATE/requests.log` | Registro manual de contagem de requisições | Admite explicitamente que o contador ponto-de-disparo não esteve ativo desde o início; contagem estimada (~150-205, "limite inferior defensável") — exatamente o anti-padrão "estimar em vez de registrar". |
| `.opencode/agents/dany-{recon,map,hypotheses,proof-review,report}.md` | Subagentes por fase com permissões deny (shell/browser/websearch deny em 4 deles) | Subagentes não têm acesso a tools de tráfego — correto. Mas nenhum deles tem schema de saída com hash/ref; `dany_handoff.py` valida shape mas não evidência. |
| `scripts/dany_handoff.py` (linhas 12-53) | Valida handoff JSON: campos exatos, artifacts ≤8 dentro de STATE/, counts, blocker code | Valida shape, não conteúdo: um artifact pode existir e estar vazio; nenhum sha256 de confirmação. |
| `scripts/cleanup_audit.py` | Registro de limpeza de arquivos sem nomes/conteúdo | OK; cobre pós-run. |
| `STATE/` (raiz do repo) | — | **Ausente** até esta run (criado agora para esta auditoria). |
| `postmortem-audit.md` | — | **CORREÇÃO (run de wiring):** o contexto da run de wiring dizia que existia; o mapa da run anterior dizia ausente. Verificação desta run: **EXISTE**, mas em outro workspace: `/home/wilkhp29/workroot/bug-bounty/programs/local-3000/20261227T-active/STATE/postmortem-audit.md` (campanha local-3000, Juice Shop). **Não existe em `bugbounty-opencode`** — o mapa da run anterior estava correto para o repo-alvo; a alegação do contexto da run de wiring só é verdadeira para o workspace `bug-bounty`. Ambos os registros anteriores estavam incompletos. |
| `STATE/blobs/` (blob store) | — | **Ausente**. Nenhum código de blob store; conteúdo grande vai inline (handoffs ≤8KB apenas por convenção, sem tool). |
| Scope enforcer na tool (browser) | — | **Ausente**. O escopo só é aplicado no Rust `origin_for` e em Python `offensive/http.py`; o browser MCP não tem allowlist. |

## Conclusão da Fase 0

Os três componentes que a tarefa pergunta existem com qualidade parcial:
1. **Wrapper browse_*: AUSENTE** — as tools MCP `browse` são chamadas cruas.
2. **bb_reserve_ids.py: existe**, persiste com 0600 + read-back; falta hash de confirmação.
3. **STATE/: existe por campanha** (khealth é o exemplo mais maduro), mas sem blob store, sem request_log.csv padronizado (logger existe, não plugado), sem sha256 de resposta.
