# Fatia 8 — loop autônomo MVP + chain planner (PROVADO)

Data: 2026-12-28. Escopo: harness localhost, sem alvo externo.

## Entregue
- `Command::Hunt { campaign, --classes, --dry-run, --max-steps }` — surface via `recon::collect_static`, gerador determinístico de hipóteses XSS/BOLA, loop de execução com gate de capability, geração downstream de hipóteses `chain:*`, resumo final com `chain_edges`.
- `class_tag`/`cap_tag`/`invariant_class` (prefixos `class:` e `chain:`), `granted_capability_tags`, `generate_chain_hypotheses`.
- `verify_class`: fingerprint de finding agora inclui `hypothesis.id` (evita colisão entre `class:*` e `chain:*` na mesma rota); `create_finding` chamado no branch Confirmed.
- `escalate_confirmed`: recebe `current_finding`; `ensure_chain_for` cria/reutiliza `Chain` e atualiza `finding_ids`; `add_chain_edge` usa chain id real e finding id real.
- `tighten_campaign` aplicado em `Campaign::open` — dir 700, arquivos 600 (lock/sqlite/wal/shm/scope, STATE, STATE/evidence, evidence JSON).

## Evidências (campanhas em campaigns/fatia8-*)
- 8a: dry-run `(ev,hyp)=(0,0)`; create `(2,3)` XSS queued, BOLA skip sem 2 principals.
- 8b: XSS `/search?q=x` CONFIRMED; BOLA `/api/Users/1` CONFIRMED (alice/bob 200, anon 401); negativos unresolved.
- 8c: findings=2 no SQLite; audit EXIT=0 issues=[] (após 8d-1 sem chmod manual).
- 8d-1: perms 700/600 sem chmod manual; audit sem `shared_file_permissions`.
- 8d-3: `fatia8-chain-test2` — chains=1, chain_edges=1 (chain=baae62ae, finding=85565bae), findings=3, chain-report EXIT 0 mostrando Bola→Xss.

## Limitações declaradas
- Export review JSONL (findings/candidates/hypotheses + proof.md com poc_sha256) NÃO implementado — audit fica `status=incomplete`, `review_stage=incomplete_review_jsonl_absent`, exit 0. Teto real seria `consistent`; `complete` é stage SQLite.
- Chain planner MVP: gera downstream apenas `chain:xss` a partir de capability `read_object`/`session`; outras combinações (SSRF→XSS, auth bypass→CSRF etc.) não implementadas.
- Cadeias com >2 elos: `ensure_chain_for` reutiliza chain do parent; profundidade>2 não testada.
- Sem teste unitário Rust do planner; prova é comportamental via harness.
