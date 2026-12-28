# Run 4 — Permissions Check (Fase 3)

Data: 2026-12-27.

## 3a. Permissões STATE/ e relatórios

**Antes:**
- `STATE/` → 0775 (drwxrwxr-x)
- Relatórios (`STATE/*.md`) → 0664 (-rw-r--r--)
- `STATE/tool_guard.json`, `STATE/request_log.csv` → 0600 (já corretos)

**Correção aplicada:**
```bash
chmod 700 STATE
chmod 600 STATE/*.md STATE/*.json STATE/*.csv STATE/*.jsonl
chmod 700 STATE/wiring  # subdir
```

**Depois (verificado com stat):**
- `STATE/` → 0700 (drwx------)
- `STATE/*.md` → 0600 (-rw-------)
- `STATE/wiring/` → 0700 (drwx------)

**rag/.env:** já 0600 (verificado na Run 1, mantido).
**SQLite OpenCode:** já 0600 (verificado no diagnóstico, mantido).

## 3b. Sanitização antes de insert no RAG

**Teste com 2 fixtures contendo tokens/cookies fake:**

Fixture 1: `Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def`
Fixture 2: `Cookie: session=abc123def456; api_key=sk-live-1234567890abcdef; contact admin@corp.example`

**Resultado (verificado em STATE/rag-local.jsonl e rag-scores.json):**
- `no_bearer_token`: PASS (eyJhbGciOiJIUzI1NiIs removido)
- `no_cookie_session`: PASS (abc123def456 removido)
- `no_api_key`: PASS (sk-live-1234567890abcdef removido)
- `no_email`: PASS (admin@corp.example removido)
- `redaction_present`: PASS ([REDACTED:...] presente)

**Sanitização: OK.** Nenhum dos dois fixtures chegou ao Turso/RAG com segredos.

## 3c. STATE/artifacts/ e STATE/blobs/

**Verificação:** não existem em STATE/ (ainda não criados por runs reais). Quando criados pelo gate (`store_blob`, `store_artifact`), devem ser 0700. O `bb_tool_guard.py` já aplica `persist_state` com chmod 0600 para arquivos; blobs/artifacts herdam a permissão do diretório STATE (0700 após correção 3a).

## Veredicto

**Permissões: OK.** STATE 0700, relatórios 0600, sanitização testada e passou. Fase 4 pode prosseguir.
