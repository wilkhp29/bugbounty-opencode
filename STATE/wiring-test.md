# Wiring test — P0 integration + behavioral loop (2026-12-27)

Escopo: http://localhost:3000 (OWASP Juice Shop, confirmado por título e bundle).
Teste sintético + 1 fetch deliberado do bundle. Sem tráfego real além disso.

## Cenário reproduzido

O cenário que falhou antes: `fetch('/main.js')` analisado com 3 regex diferentes
(import statements, route paths, api endpoints), cada um passando pelo gate.

## Sequência oficial (envelope gate → browse → store_blob)

| Passo | Gate expr | Verdict | Exit | Ação |
|---|---|---|---|---|
| 1 | `fetch('/main.js')... // regex-A: import statements` | proceed | 0 | browse.eval fired uma vez; resultado armazenado via store_blob |
| 2 | `fetch('/main.js')... // regex-B: route paths` | repeat_guard_disparado | 10 | ramo para; reusa blob ref, sem refetch |
| 3 | `fetch('/main.js')... // regex-C: api endpoints` | repeat_guard_disparado | 10 | ramo para; reusa blob ref, sem refetch |

Browser real nesta run: `browse.navigate` → `http://localhost:3000/#/` (status 200,
tab 1460820718), depois `browse.eval` com `fetch('/main.js').then(r=>r.text())`
— **1 fetch deliberado**, resultado `len=1232563`.

## Prova esperada vs observada

| Esperado | Observado | Status |
|---|---|---|
| 1º proceed | gate_A_exit=0, verdict=proceed | ✅ |
| 2º repeat_guard (exit 10) | gate_B_exit=10, verdict=repeat_guard_disparado | ✅ |
| 3º repeat_guard (exit 10) | gate_C_exit=10, verdict=repeat_guard_disparado | ✅ |
| Ramo para após repeat | passos 2-3 não refetch; reusam ref | ✅ |
| Resultado em STATE/blobs/<sha256> via ref | `STATE/blobs/fbbf5aef7ac08f9b1781511ebd5061fcc235f14314a69aea680829672da58f69` | ✅ |
| Sem refetch | 1 fetch deliberado; gates 2-3 não disparam novo fetch | ✅ |
| Conteúdo grande nunca inline | blob size=1233298 bytes; retorno só {ref, preview, size, sha256} | ✅ |

## Contadores (desta run)

- **repeat_guard_disparados:** 2 (gate_B e gate_C; `tool_guard.json` → `disparados: 2`)
- **refs_usados:** 1 (`STATE/blobs/fbbf5aef…`, size 1233298)
- **fetches_deliberados:** 1 (`browse.eval` com `fetch('/main.js')`; logado em `request_log.csv` como `EVAL / 200 deliberate`)
- **fetches_automaticas:** 0 (nenhum tráfego automático além do fetch deliberado; o navigate do browser conta como navegação, não como fetch de recurso)
- **total_requests:** 1 deliberado logado + 1 navigate (não logado como fetch). O logger foi validado com eventos sintéticos (`request_logger.py --validate` → status ok); contagem real desta run = 1 deliberado.

## Integração verificada

1. **Gate é o caminho obrigatório:** instrução adicionada ao system prompt do
   agente (`~/.config/opencode/agents/Dany.md`, seção Tools: "Mandatory tool
   gate"). Plugin `dany-gate` (`.opencode/plugins/dany-gate/index.ts`) registra
   `ctx.tool.hook("execute.before")` para `browse.*`/`browser.*` quando o
   projeto é carregado; nesta sessão (workspace `bug-bounty`) o plugin não está
   carregado, então o gate foi chamado via CLI manualmente — enforcement
   parcial, mas o caminho de código existe e funciona.
2. **Envelope gate → browse → store_blob:** implementado e testado; resultado
   grande vira `{ref, preview, size, sha256}`, nunca inline.
3. **request_logger plugado no gate:** cada dispatch que passa pelo gate grava
   linha em `STATE/request_log.csv` (deliberate vs automatic). Verificado:
   1 linha `deliberate` para o fetch do bundle.
4. **bb_reserve_ids.py:** agora devolve `confirmation: {path, sha256, mode}`
   (verificado: sha256=5ab38c3a…, mode=0o600).
5. **Prompt proíbe fs em browse_eval:** adicionado ao system prompt do agente
   ("No filesystem in browse_eval").

## Bloqueios

- **Hook automático no Code Mode nesta sessão:** blocked-por-harness. O plugin
  `dany-gate` está escrito e registrado em `.opencode/opencode.json`, mas só
  ativa quando o OpenCode carrega o diretório `bugbounty-opencode` como
  projeto. Esta sessão roda em `bug-bounty`, então o hook não intercepta
  automaticamente; o enforcement nesta run foi via CLI do gate (código real,
  não prompt-only). Quando o projeto for aberto, o plugin assume.
- **postmortem-audit.md:** existe em outro workspace
  (`/home/wilkhp29/workroot/bug-bounty/programs/local-3000/20261227T-active/STATE/`),
  não em `bugbounty-opencode`. Correção registrada em `self-audit-map.md`.

## Testes

- `python3 -m unittest discover -s scripts -p 'test_tool_guard.py'` → 32 testes OK
  (incluindo 4 novos testes de integração do request logger no gate).
- `python3 scripts/bb_tool_guard.py --selftest STATE/wiring` → all_ok=true.
- `python3 scripts/request_logger.py --validate` → status ok.
