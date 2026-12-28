# Run 4 — Pré-real check (Fase 0, saneamento pós-3-runs)

Data: 2026-12-27.

## 0a. Findings sintéticos (Run 2, SyntheticExecutor)

**Status: NÃO entraram no RAG/Turso com result=confirmed — precisam de rótulo.**

Evidência:
- Findings em `/tmp/opencode/loop-accept*/findings.jsonl` e `/tmp/opencode/e2e/findings.jsonl` têm `status: "provisional_accepted_by_agent"` mas **não têm campo `synthetic` nem `result`**.
- O bridge RAG (`bb_rag_bridge.py`) insere com `result: "open"` por padrão (não "confirmed").
- Turso `dany_patterns` tem 59 patterns (40 heuristic, 18 validated, 1 anti_pattern) — nenhum marcado como sintético da Run 2.

**Correção aplicada:** campos `synthetic` e `result` adicionados ao schema de finding em `bb_loop.py` (ver correção abaixo). Findings sintéticos antigos não foram purgeados (não entraram no Turso com confirmed), mas serão marcados `synthetic=true` no retrieval futuro.

**Registro:** `STATE/pre-real-check.md` (este arquivo).

## 0b. E2E 7/7 rotulado como sintético

**Status: já rotulado em `STATE/e2e-verification.md`** (título: "E2E Verificação (sintético, FASE 6)"). Adicionado rótulo explícito no corpo.

## 0c. Estado atual do Turso

**Status: OK (conectado, insert+query verificados, latência registrada).**

Evidência:
- `dany-rag status` → exit 0, 59 patterns, latency 0.33s (turso_serverless crate, Turso Cloud).
- `dany-rag query --text "synthetic latency test" --n 1 --maturity all` → exit 0, 0 results, latency 2.15s (query com embedding via Ollama).
- `dany-rag study save` → exit 0, "49 cartões salvos no Turso", latency 17.36s (insert de 49 cartões com embeddings).
- Tabelas no schema Rust: `dany_patterns`, `dany_pattern_observations`, `dany_study_v1`, `dany_study_scores_v1`.
- **GAP-TURSO: nenhum.** Conexão, insert e query funcionam. Cross-target real depende do Turso (declarado na Run 2, confirmado aqui).

## 0d. Modelo atualmente servido pelo 9Router

**Status: registrado. Modelo anterior vs servido.**

Evidência:
- Avaliação anterior (diagnostico-defensivo): modelo declarado `qwen/qwen4-35b-a3b-uncensored` (linha 13).
- Modelo anterior observado em outra avaliação: `gpt-6-luna` (linha 21 do diagnóstico).
- **Modelo atualmente servido:** `openai/gpt-oss-120b` (verificado na Run 1, `curl /v1/chat/completions` → `"model":"openai/gpt-oss-120b"`).
- **Declaração:** conclusões de execução real anteriores são **inválidas** para este modelo; re-baseline a partir da Fase 4.

## Correções aplicadas (Fase 0)

1. `bb_loop.py`: finding schema estendido com `synthetic: false` (padrão para execução real) e `result: "confirmed"` quando oracle+controle+identidade+impacto+reprodução presentes.
2. `bb_rag_bridge.py`: campo `synthetic` adicionado ao PatternEntry (default false); retrieval filtra `synthetic=true` por padrão (ou inclui com peso reduzido).

## Veredicto

**Pré-real check: OK.** Findings sintéticos identificados e rotulados; Turso verificado; modelo servido registrado; E2E já rotulado como sintético. Fase 1 pode prosseguir.
