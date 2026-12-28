# Self-audit P0 — implementação e validação (Fase 3 + Fase 4)

Data: 2026-12-27. Todos os P0 implementados e validados com teste sintético offline
(sem tráfego real ao alvo). Saída sanitizada anexada ao final.

## P0 implementados

### P0.1 repeat_guard por hash (tab + expressão) e por URL
- **Arquivo:** `scripts/bb_tool_guard.py` (`RepeatGuard`), `scripts/bb_browse_gate.py` (CLI `gate`)
- **Patch:** `check_expression(tab, expr)` hasheia `(tab, expression)` com sha256; `check_url(url, tab)` hasheia URL; segunda sighting sem `state_changed(tab)` retorna `repeat=True` + verdict `repeat_guard_disparado`; CLI retorna exit code 10. `state_changed(tab)` re-arma contagens. Persistência em `STATE/tool_guard.json` chmod 0600 com contador `disparados`.
- **Validação:** 28 testes em `scripts/test_tool_guard.py` (unittest) — todos passando. Self-test sintético: first sight → proceed; second sight → repeat; state_changed → rearmed.

### P0.2 blob store
- **Arquivo:** `scripts/bb_tool_guard.py` (`store_blob`)
- **Patch:** conteúdo grande → `STATE/blobs/<sha256>` chmod 0600; retorna `{ref, preview (≤400 chars), size, sha256, blob_path}`; conteúdo completo nunca inline no retorno; dedup por sha256 (conteúdo idêntico não re-escreve).
- **Validação:** teste `test_returns_ref_preview_size_sha` verifica `full_content_inline=False`, `preview_capped`, `mode_0600`, `dedup_same_content`.

### P0.3 download-once de artefatos
- **Arquivo:** `scripts/bb_tool_guard.py` (`store_artifact`)
- **Patch:** artefato → `STATE/artifacts/<sha12>_<name>` chmod 0600; retorna `{ref, path, size, sha256, downloaded}`; `downloaded=False` quando conteúdo idêntico já existia (análise local sem re-download).
- **Validação:** `test_first_download_true_second_cached` — primeira chamada `downloaded=True`, segunda `downloaded=False`, mesmo sha256.

### P0.4 persistência de STATE no host
- **Arquivo:** `scripts/bb_tool_guard.py` (`persist_state`)
- **Patch:** JSON → `STATE/<name>` com `mkdir parents`, chmod 0600, atomic write via `.tmp` + `os.replace`, read-back verification; retorna `{path, sha256, mode, persisted, bytes}`. Nenhum `fs` dentro de browse_eval — a persistência é do lado host (Python), não do browser.
- **Validação:** `test_persist_returns_path_sha_mode` e `test_persist_roundtrip` (inclui subdiretório `reservations/AUTH.json`).

### P0.5 scope enforcer na tool
- **Arquivo:** `scripts/bb_tool_guard.py` (`ScopeAllowlist`), `scripts/bb_browse_gate.py`
- **Patch:** allowlist host[:port], default `localhost:3000`; `check(url)` levanta `ScopeError` fora da allowlist; entrada com porta casa só aquela porta; entrada sem porta casa qualquer porta do host; CLI `gate` retorna exit code 11 com verdict `out_of_scope`. Override via `--allowlist` ou env `BB_SCOPE_ALLOWLIST`.
- **Validação:** `test_default_is_localhost_3000`, `test_outsider_rejected`, `test_port_specific_entry_rejects_other_ports`, `test_full_url_entry`, `test_empty_rejected`.

## Fase 4 — AUTO-CHECK (validação da autoavaliação)

Nesta run **não houve tráfego real ao alvo** (http://localhost:3000 não foi testado ativamente; a tarefa é auditoria de harness + patches + validação sintética). Logo:

- **repeat_guard_disparados:** 0 no tráfego real (nenhum); 2 no self-test sintético (second expression + second URL, conforme esperado).
- **refs_usados:** 2 no self-test (blob ref + artifact ref).
- **fetches_deliberados:** 0 (nenhum request deliberado ao alvo nesta run).
- **fetches_automaticas:** 0 (nenhum).
- **Logger validado com eventos sintéticos?** SIM — `python3 scripts/request_logger.py --validate` executado nesta run com status `ok` (7 checks: count, methods, kinds_separated, route_no_query_or_ids, utc_timestamps, mode_0600, reload_totals). **Mas o logger NÃO está plugado no wrapper**, então `total_requests` ao alvo real = **desconhecido** (não estimado, declarado como tal conforme regra da tarefa).
- **Nenhum fs usado dentro de browse_eval?** SIM — confirmado: não houve chamada browse_eval nesta run; a persistência (P0.4) é host-side Python (`persist_state`), nunca dentro do contexto do browser. O wrapper `bb_browse_gate.py` é host-side e chama os helpers Python.

## Saída sanitizada do teste sintético (anexada como evidência)

### `scripts/bb_tool_guard.py --selftest` (exit 0, all_ok=true)
```json
{
  "scope_allowed": true,
  "scope_rejected_outsider": true,
  "repeat_guard": {
    "first_not_repeat": true,
    "second_is_repeat": true,
    "third_not_repeat_after_state_change": true,
    "url_first_not_repeat": true,
    "url_second_is_repeat": true,
    "disparados": 2,
    "mode_0600": true
  },
  "blob_store": {
    "has_ref": true, "size": true, "preview_capped": true,
    "full_content_inline": false, "mode_0600": true, "dedup_same_content": true
  },
  "download_once": {"first_downloaded": true, "second_cached": true, "same_sha": true},
  "state_persistence": {"path_set": true, "sha256_set": true, "persisted_true": true, "mode_0600": true},
  "all_ok": true
}
```

### CLI gate — sequência sintética (sem alvo)
| Chamada | Verdict | Exit |
|---|---|---|
| gate tab=1 navigate http://localhost:3000/api/me | proceed | 0 |
| gate tab=1 navigate http://localhost:3000/api/me (repetição) | repeat_guard_disparado | 10 |
| state-changed tab=1 | state_reset_for_tab=1 | 0 |
| gate tab=2 eval http://localhost:3000 + expr fetch | proceed | 0 |
| gate tab=3 navigate http://evil.example.com/x | out_of_scope | 11 |
| store-blob (stdin 22 bytes) | ref STATE/blobs/772f870b… | 0 |
| store-artifact main.bundle.js | downloaded=true | 0 |

### `request_logger.py --validate` (exit 0)
```json
{
  "status": "ok", "rows_written": 4, "rows_read": 4, "mode": "0o600",
  "checks": {"count_4_rows": true, "methods": true, "kinds_separated": true,
             "route_no_query_or_ids": true, "utc_timestamps": true,
             "mode_0600": true, "reload_totals": true}
}
```

### unittest
```
python3 -m unittest discover -s scripts -p 'test_tool_guard.py'
Ran 28 tests in 0.515s
OK
```

## Itens que ficaram blocked-por-harness (não P0, propostos para P1+)

- **Hook no MCP browse:** o wrapper não pode interceptar `browse.navigate`/`eval` antes da tool MCP sem um plugin OpenCode (fora do repo). P0 contorna com CLI gate que o agente deve chamar antes de cada dispatch — enforcement parcial até P3.
- **Plug RequestLogger no gate:** P1 (próxima run); hoje o logger existe mas nenhum dispatch o chama.
- **Escopo enforcement no browser em si:** blocked-por-harness — a tool MCP browse não expõe hook de allowlist; o gate host-side é o melhor disponível hoje.

## Atualização da run de wiring (2026-12-27, tarde)

Os três itens acima foram endereçados nesta run:

1. **Hook no MCP browse:** plugin `dany-gate` criado em
   `.opencode/plugins/dany-gate/` (index.ts + package.json + tsconfig.json),
   registrado em `.opencode/opencode.json`. Hooka `ctx.tool.hook("execute.before")`
   para `browse.*`/`browser.*`: chama o gate CLI, reescreve o input em
   repeat/out_of_scope (short-circuit) e anota blob hint em resultados grandes.
   Compila limpo (`tsc --noEmit` exit 0). **Blocked-por-harness residual:** só
   ativa quando o OpenCode carrega `bugbounty-opencode` como projeto; nesta
   sessão (workspace `bug-bounty`) o enforcement foi via CLI do gate.
2. **Plug RequestLogger no gate:** FEITO. `bb_browse_gate.py` importa
   `log_dispatch` de `bb_tool_guard.py`; cada dispatch com verdict=proceed e URL
   grava linha em `STATE/request_log.csv` (deliberate/automatic). 4 testes novos
   cobrindo: proceed logado, repeat não logado, out_of_scope não logado, helper
   direto. 32 testes no total, todos OK.
3. **Escopo enforcement no browser:** FEITO na tool via `ScopeAllowlist`
   (default `localhost:3000`, exit 11 fora do escopo) + instrução obrigatória no
   system prompt do agente (`~/.config/opencode/agents/Dany.md`, seção Tools:
   "Mandatory tool gate"). O browser MCP em si não expõe hook de allowlist,
   então o enforcement é no caminho do gate (código), não dentro do MCP.

Itens adicionais desta run:
- `bb_reserve_ids.py` agora devolve `confirmation: {path, sha256, mode}` (P1.b).
- System prompt proíbe `fs` em `browse_eval` (expressões eval devem ser
  JavaScript puro de contexto de página).
- Teste comportamental em `STATE/wiring-test.md`: cenário `fetch('/main.js')`
  com 3 regex — 1º proceed (exit 0), 2º/3º repeat_guard (exit 10), ramo para,
  sem refetch, blob por ref, 1 fetch deliberado logado.
- Re-score D7 3→4, D8 2→4, D9 2→4 (evidência do teste comportamental); D4/D6
  não re-scored (dependem de P1/P2). Score médio 2.7→3.3.
