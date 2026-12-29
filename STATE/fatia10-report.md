# Fatia 10 — chain planner multi-regra + dedup (PROVADO)

Data: 2026-12-28.

## 10a — CHAIN_RULES (5 regras) + loop multi-regra
- `const CHAIN_RULES: &[(&str,&str)]` = [read_object→xss, read_object→open_redirect, db_read→auth_bypass, ssrf_internal→info_leak, session→xss].
- `generate_chain_hypotheses` reescrito: itera regras, dedupe por (route, chain:downstream), usa parent certo por cap, exige `class:<downstream>` na rota.
- Unit test `chain_rules_create_multiple_downstream_classes` (3 chains distintos + idempotência).

## 10b — harness combinado BOLA + XSS + OpenRedirect
- Campanha `fatia10-chain-multi`: `chain_hypotheses=6`, `chain_edges=2`, `chains=1`, `chain-report` com 3 findings.
- Bug exposto: binário stale (cargo test não rebuilda `target/debug/dany-runtime`); corrigido com `cargo build` antes do harness.

## 10c — dedup finding/capability/object
- Helpers `find_finding_by_class_and_path`, `find_capability_by_kind_scope`, `find_object_by_canonical`.
- `verify_class`: antes de `create_finding`, procura por `(class, path)`; reusa ID se existir (chain:* e class:* na mesma rota colidem no mesmo finding).
- `escalate_confirmed`: dedup cap (`kind+object_scope`) e object (`canonical_id`).
- 2 unit tests dos helpers.
- Resultado: findings=3 únicos (Bola, OR, XSS), capabilities=3, objects=3, chains=1 com 3 findings, edges=2 apontando para IDs canônicos.

## Suítes
- Rust: 54 passed, 0 failed, 1 ignored.
- Python: 495 OK.
