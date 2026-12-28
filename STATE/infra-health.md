# Run 1 — Health Check da Infra (read-only)

Data: 2026-12-27. Escopo: nenhum tráfego a alvo nesta run (só componentes internos + 1 chamada LLM de diagnóstico).

| Componente | Status | Evidência |
|---|---|---|
| OpenCode | **OK** | Sessões criadas via `tools.opencode.session.create`; plugin watcher ativo (`opencode.log`: "watcher started ... dany-gate/index.ts") |
| SQLite OpenCode | **OK** | `~/.local/share/opencode/opencode.db` (443 MB, WAL ativo); `session_v2`, `session_message`, `session_part` consultáveis via sqlite3; sessão `ses_d4670f3baffeiKKx2zSRCkn6Tr` persistida |
| 9Router (rota nexo-free-hacking) | **OK parcial** | `curl http://127.0.0.1:20128/v1/models` → 200 com `nexo-free-hacking` (context 128000, tools+reasoning); chat completion retorna 200 mas **streama SSE mesmo com `stream:false`** (gap — ver abaixo) |
| Provedor de IA (ping leve) | **OK** | `curl /v1/chat/completions` max_tokens=20 → 200, model servido `openai/gpt-oss-120b`, finish_reason=length (resposta curta mas válida) |
| Runtime Rust (dany-runtime) | **OK** | `dany-runtime --help` → 16 comandos; `init http://localhost:3000` → campanha criada em `/tmp/opencode/rt-work/ed470c35.../campaign.sqlite3`; `status` → `{"stage":"intake","target":"http://localhost:3000","events":1}`; tabelas: action_keys, actions, events, evidence, findings, hypotheses, state |
| Ollama BGE-M3 | **OK** | `ollama list` → `bge-m3:latest` (1.2 GB); `curl /api/embed` → embedding 1024 dims retornado |
| Dany RAG Rust | **OK** | `dany-rag health` → "Turso Cloud reachable; local embedding ready (1024 dimensions)"; `dany-rag status` → tabela `dany_patterns`, 59 patterns (40 heuristic, 18 validated, 1 anti_pattern); comandos: study/ingest/learn/query/status/legacy-audit/purge-legacy/health |
| Turso Cloud | **OK** | `rag/.env` com TURSO_DATABASE_URL + TURSO_AUTH_TOKEN (valores redigidos); `study save` → "49 cartões salvos no Turso"; query com `--maturity all` executa (retorna vazio por distância > 0.4, não por erro) |
| Python: Saúde e auditoria | **OK** | `dany_health.py --help` OK; `opencode_integrity.py --help` OK; `cleanup_audit.py --help` OK |
| Python: Caderno local | **OK** | `study_notes.py --help` OK; `study_history.py --help` OK; `study_recall.py --help` OK |
| Python: Estudos e avaliação | **OK parcial** | `study_metrics.py --help` OK mas `--help` dispara `invalid_or_empty_input` (script espera input, não é CLI de ajuda); `study_review.py --help` OK; `audit_report.py` sem args → JSON `{"status":"incomplete"}` (comportamento esperado) |
| Python: Remediação | **OK** | `remediation_catalog.py --help` OK; `remediation_metrics.py --help` OK |
| P0: bb_browse_gate.py | **OK** | import OK; 34 unittest OK; selftest `all_ok: true`; exit codes 0/10/11 verificados em run anterior |
| P0: plugin dany-gate | **OK parcial** | `tsc --noEmit` exit 0; marker `.dany-gate-setup` escrito (setup() roda, stateDir correto); hook log `.dany-gate-hook-log` mostra `tool=execute`, `tool=browse_navigate` interceptados; **mas** `runGate` retorna `gate_parse_error` no hook (spawnSync do CLI falha dentro do processo do OpenCode — ver gap) |
| P0: request_logger.py | **OK** | `--validate` em CSV sintético → `{"status":"ok","rows_written":4,"rows_read":4,"mode":"0o600"}` |
| P0: bb_reserve_ids.py | **OK** | `confirmation: {path, sha256: 1fcc5ba0..., mode: 0o600}` retornado |
| P0: scope enforcer | **OK** | `ScopeAllowlist` default `localhost:3000`; exit 11 para fora do escopo (testado em run anterior, 34 testes cobrem) |

## Gaps de infra identificados (não bloqueantes)

1. **GAP-LLM-STREAM:** 9Router retorna SSE (`data: {...}` chunks) mesmo com `stream:false` em algumas rotas. O runtime Rust (`dany/src/llm.rs:82`) faz `response.json()` direto → falha com "expected value at line 1 column 1". Workaround: `stream:false` funciona em alguns casos (gpt-oss-120b retornou JSON único); o modelo roteado varia. **Impacto:** `llm-check` e `plan-hypotheses` do runtime podem falhar intermitentemente. **Fix proposto:** parser SSE no `llm.rs` (P1).
2. **GAP-PLUGIN-SPAWN:** o plugin `dany-gate` chama `spawnSync("python3", [GATE_SCRIPT, ...])` dentro do processo do OpenCode e recebe `gate_parse_error`. O CLI funciona manualmente. Causa provável: PATH diferente no processo do servidor OpenCode, ou stdout capturado de forma diferente. **Impacto:** o hook intercepta mas não consegue executar o gate → loga `gate_parse_error` em vez de `proceed`/`repeat`. **Fix proposto:** usar path absoluto do python3 (`/usr/bin/python3`) e capturar stderr para diagnóstico (P1).
3. **GAP-STUDY-METRICS:** `study_metrics.py --help` retorna `invalid_or_empty_input` em vez de ajuda (o script não usa argparse com --help). **Impacto:** baixo (documentar uso correto). 

## Componentes essenciais — veredicto

**Infra minimamente OK.** Todos os componentes essenciais (OpenCode, SQLite, 9Router, Ollama, Rust runtime, RAG/Turso, P0 harness) estão operacionais. Os gaps são de robustez (streaming SSE, spawn do plugin), não de disponibilidade.

**blocked-por-infraestrutura:** nenhum componente essencial está down. Run 2 pode prosseguir.
