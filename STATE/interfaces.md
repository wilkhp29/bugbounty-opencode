# Run 1 — Interfaces Reais (assinaturas exatas)

Data: 2026-12-27. Mapeado por inspeção de código + chamadas reais.

## 1a. Dany RAG Rust (`dany-rag`, Turso Cloud)

**Binário:** `/home/wilkhp29/workroot/bugbounty-opencode/rag/target/release/dany-rag`
**Launcher:** `scripts/dany-rag.sh` (carrega `rag/.env` via `DANY_RAG_ENV_FILE`)

### query(texto, filtros, top_k)
```
dany-rag query --text <TEXT> [--surface <SURFACE>] [--category <CATEGORY>]
               [--n <N>] [--max-distance <MAX_DISTANCE>] [--maturity <validated|all>]
```
- Retorno: JSON `{query, filters:{category,surface}, maturity_filter, max_distance, results:[{id, document, metadata:{surface,category,technique,maturity,created_at,schema_version,validated_observations}, distance, similarity, screening}], no_match_reason}`
- Distância: cosseno (`vector_distance_cos`), threshold padrão 0.4
- **Testado:** `query --text "authorization bypass IDOR" --n 3 --maturity all` → `results: []` (no_match_reason: "no pattern passed the filters and distance threshold")

### insert(texto_sanitizado, vetor, metadata) — **EXISTE como `ingest`**
```
dany-rag ingest <FILE> [--state-dir <STATE>]
```
- FILE: JSON com schema `VulnerabilityPattern` (`rag/src/main.rs:78-90`):
  ```json
  {id, surface, category, technique, maturity, summary,
   recognition_signals:[], verification_steps:[],
   false_positive_controls:[], safe_test_guidance}
  ```
- **PRÉ-CONDIÇÃO OBRIGATÓRIA:** exige proof envelope em `STATE/rag_candidate.json` com `proof.type=="finding"`, finding `status=="confirmed"` com `stability_runs>=2`, candidate `status=="verified"` com `verification_session_id`, e PoC existente no workspace (`rag/src/main.rs:407-509`).
- INSERT: `INSERT INTO dany_patterns (id,surface,category,technique,maturity,document,embedding,created_at) VALUES (...) ON CONFLICT(id) DO UPDATE SET ...` (upsert, `rag/src/main.rs:553-570`)
- Embedding: gerado via Ollama BGE-M3 a partir do `document` concatenado
- **GAP-RAG-1:** `ingest` exige um finding confirmado com proof envelope completo — não há insert direto para padrões heurísticos sem finding. Para o loop da Run 2, isso significa que padrões "provisional_accepted_by_agent" precisam de um caminho alternativo.

### update(id, score/result) — **EXISTE parcialmente como `learn`**
```
dany-rag learn --pattern-id <PATTERN_ID> --event-id <EVENT_ID> [--state-dir <STATE>]
```
- Registra reuse confirmado em `dany_pattern_observations` (event_id UUID, pattern_id FK)
- **PRÉ-CONDIÇÃO:** mesmo proof envelope de `ingest`
- **GAP-RAG-2:** `learn` só incrementa (não decrementa). Não há `update_score(pattern_id, delta)` com delta negativo para feedback retroativo. O `study grade` faz isso mas só para o deck de estudo (`dany_study_v1`, `dany_study_scores_v1`), não para `dany_patterns`.
- **Solução proposta (Run 2):** bridge `bb_rag_bridge.py` mantém `STATE/rag-scores.json` local como prior no retrieval; feedback negativo decrementa lá.

### delete — **NÃO EXISTE para dany_patterns**
- `purge-legacy --confirm` dropa a tabela legada target-linked, não padrões genéricos.
- **GAP-RAG-3:** sem delete para `dany_patterns`. Correção retroativa = decrementar score no bridge local.

### namespace — **NÃO EXISTE**
- Sem campo de namespace/target/domain no schema `dany_patterns`. Isolamento por target é impossível no RAG atual.
- **GAP-RAG-4:** cross-target depende de Turso compartilhado sem namespace. O bridge local (`STATE/rag-scores.json`) pode adicionar domain como prior, mas o retrieval do RAG não filtra por domínio.

### metadata filtrável — **PARCIAL**
- Filtros disponíveis: `surface`, `category`, `maturity`
- Metadados retornados: `surface, category, technique, maturity, created_at, schema_version, validated_observations`
- **GAP-RAG-5:** metadata não é filtrável por `domain`, `complexity`, `result`, `source`, `recency_ts`, `human_review` (campos pedidos na Run 2). O bridge local precisa manter esses campos.

## 1b. Ollama BGE-M3

- **Endpoint:** `http://127.0.0.1:11434` (config em `rag/.env`: `DANY_OLLAMA_URL`)
- **Modelo:** `bge-m3` (`DANY_OLLAMA_MODEL`)
- **Dimensão:** 1024 (confirmado por `dany-rag health` e resposta de `/api/embed`)
- **Latência:** embedding sintético "authorization bypass IDOR test" → resposta imediata (<1s)
- **Uso no RAG:** `cfg.embed(&text)` em `rag/src/main.rs` gera vetor para query e ingest

## 1c. Turso Cloud

- **Conexão:** `TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN` em `rag/.env` (redigidos)
- **Tabelas:**
  - `dany_patterns (id PK, surface, category, technique, maturity CHECK IN ('validated','heuristic','anti_pattern'), document, embedding BLOB, created_at)`
  - `dany_pattern_observations (event_id PK, pattern_id, recorded_at)`
  - `dany_study_v1 (model, id, lesson, source, embedding, reviews, ...)` — deck de estudo
  - `dany_study_scores_v1 (pattern, hits, misses)` — scores de estudo
- **Sync:** o RAG Rust escreve direto no Turso via `turso_serverless` crate (sem sync local). O que sai do local: texto do pattern (sanitizado, target-free) + embedding. Credenciais ficam só em `rag/.env` (chmod 0600).
- **O que entra:** query results (JSON), study recall context

## 1d. Runtime Rust (`dany-runtime`)

- **Binário:** `dany/target/release/dany-runtime`
- **SQLite schema** (`campaign.sqlite3`):
  ```sql
  state (key PK, value)
  events (id PK, payload, created_at)
  actions (id PK, idempotency_key UNIQUE, payload, state)
  action_keys (idempotency_key PK, action_id FK, state)
  evidence (id PK, payload, created_at)
  hypotheses (id PK, payload, status, priority, created_at)
  findings (id PK, fingerprint UNIQUE, payload, severity, created_at)
  ```
- **Comandos:** init, status, demo-cycle, propose, observe, hypothesize, hypotheses, next-hypothesis, resolve-hypothesis, llm-check, plan-hypotheses, recon-static, validate-get, findings
- **Como Python lê/escreve:** via `sqlite3` stdlib ou CLI. O runtime usa `rusqlite` bundled. STATE/ (JSONL/JSON) é a fonte de verdade; sync para SQLite é feito pelo runtime ao registrar eventos. **Contrato:** Python escreve JSONL em STATE/; runtime lê via `dany-runtime observe/hypothesize` ou Python lê SQLite diretamente para relatórios.
- **LLM:** `dany/src/llm.rs` — `complete_json(system, user, max_tokens)` via `DANY_LLM_BASE_URL` (default `http://127.0.0.1:20128/v1`), `DANY_LLM_MODEL` (default `nexo-free-hacking`), `DANY_LLM_API_KEY`. **GAP:** resposta SSE não é parseada (ver infra-health).

## 1e. 9Router

- **Endpoint:** `http://127.0.0.1:20128/v1` (config `~/.config/opencode/opencode.json` provider `9router`)
- **Chamada programática:**
  ```
  POST /v1/chat/completions
  Headers: Content-Type: application/json, Authorization: Bearer <apiKey>
  Body: {model, messages:[{role,content}], max_tokens, temperature, response_format?}
  ```
- **Modelo padrão:** `nexo-free-hacking` (rota para `openai/gpt-oss-120b` ou `qwen/qwen4-35b-a3b-uncensored` dependendo da carga)
- **Custo por request:** não exposto pela API; tokens retornados em `usage.{prompt_tokens,completion_tokens,total_tokens}`. Sem billing visível — tratar como custo desconhecido, registrar tokens por request.
- **Gotcha:** retorna SSE streams mesmo com `stream:false` em alguns casos (ver infra-health GAP-LLM-STREAM).

## 1f. Utilitários Python

### Saúde e auditoria
- `dany_health.py [--budget N] [--context-only]` → snapshot JSON read-only (nunca imprime texto de mensagem)
- `opencode_integrity.py --help` → verificação de integridade
- `cleanup_audit.py --help` → auditoria de limpeza
- `audit_report.py <campaign-dir> [--compact]` → JSON schema_version 1; exit 0=OK, 1=discrepâncias, 2=incomplete

### Caderno local (estudos)
- `study_notes.py --help` → notas de estudo
- `study_history.py --help` → histórico
- `study_recall.py --help` → recall de estudo
- `study_review.py --help` → revisão

### Estudos e avaliação
- `study_metrics.py` → lê JSONL de stdin (campos: id, valid_json, supported, leaked, expected[], retrieved[], cited[]) → agrega. **Não tem --help** (gap menor).
- `check_local_calculator.py --help` OK; `compare_calculator.py --help` OK

### Remediação
- `remediation_catalog.py` → fichas de remediação versionadas. Schema: `{cve, cwe, produto, correcao, boletim, patch, consulta, parecer, revisao}`. Título: `boletim/CVE-XXXX-XXXXX`. CVE regex `CVE-[0-9]{4}-[0-9]{4,}`, CWE `CWE-[1-9][0-9]*`. URLs HTTPS sem credenciais/query/fragment. `parecer IN (pendente, aprovada, rejeitada)`; pendente → revisao null; aprovado/rejeitada → revisao `REV-[0-9]{1,12}`.
- `remediation_metrics.py` → indicadores agregados. Schema: `{decisao IN (aceito, falso_positivo, duplicado, inconclusivo, pendente), abertura, correcao, verificacao, revisao, evidencia, referencia_correcao, comprovante}`. Refs `REFFIELD-[A-Z]{2,8}-[0-9]{1,12}`.

### P0 do harness
- `bb_browse_gate.py gate|state-changed|store-blob|store-artifact|log-automatic` → JSON; exit 0/10/11/2
- `bb_tool_guard.py --selftest <dir>` → JSON `all_ok`
- `request_logger.py [--validate CSV]` → JSON status
- `bb_reserve_ids.py --lane AUTH|BL|EXP --hypotheses N --candidates M` → JSON com `confirmation:{path,sha256,mode}`
