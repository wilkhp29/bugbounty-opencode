# Fatias 11–15 — consolidação (PROVADO)

Data: 2026-12-29. Escopo: harness localhost, sem alvo externo.

## 11a — REPORT.md determinístico
- `Command::Report { campaign, --out }` gera `STATE/REPORT.md` + `./REPORT.md` idênticos (600), opcional `--out`.
- Sumário executivo, findings ordenados por severidade, chains + edges, verification runs, principals (sem secret_ref), limitations.
- `sanitize_text` em campos livres; chain name (UUID gerado pelo runtime) não passa pelo sanitizer.
- `redact()` → `sanitize_text()` no bloco report (16 chamadas).
- Harness 11b: 10/10 checks OK, zero vazamento de tokens, `REPORT.md == STATE/REPORT.md` (6660 bytes).

## 12a — Race / TOCTOU
- `VerificationClass::Race` (High). Oráculo: N concurrent POST → ok_count>=2 + follow-up rejeitado = Confirmed.
- Rule `once_only` (via framework 14a) ou `DANY_RACE_BODY` env (fallback).
- Capability: `WriteObject` "double effect".
- Harness 12b: 3 endpoints — `/redeem-race` CONFIRMED (5/5 conc, followup 409), `/redeem-locked` Unresolved (1/5), `/redeem-idempotent` Unresolved (idempotente). Sensibilidade + especificidade limpas.

## 13a — SSTI + XXE
- `VerificationClass::Ssti` (High, `CodeExec`): 5 payloads (`{{7*'7'}}→7777777`, `{{7*7*7*7}}→2401`, `${7*7*7*7}`, `<%= 7*7*7*7 %>`, `#set($x=7*7*7*7)$x`); confirma se computado aparece e não no baseline.
- `VerificationClass::Xxe` (High, `FileRead`): POST XML com `<!ENTITY xxe SYSTEM "file:///etc/passwd">`; confirma `root:x:0:0` ausente no baseline benigno. Tenta `application/xml` e `text/xml`.
- Harness 13b: `/tpl` SSTI CONFIRMED (5/5 payloads), `/tpl-safe` Unresolved, `/parse-xml` XXE CONFIRMED, `/parse-xml-safe` Unresolved. Sem cross-class FP.

## 14a/b — Framework de rules (fundação + race por endpoint)
- Tabela `rules(id, payload, kind, path, created_at)`; struct `Rule { kind, path, body, concurrency, content_type, requires }`.
- `Command::LoadRules { campaign, file }` (JSON array ou `{"rules":[...]}`) e `Command::ListRules`.
- Helpers `load_rules` / `list_rules` / `find_rule(kind, path)`.
- `verify_race` consulta `find_rule("once_only", path)` antes do env — rule > env > Inconclusive.
- Harness 14b: sem `DANY_RACE_BODY`, config com 1 rule em `/redeem-race` → race CONFIRMED; `/redeem-locked` e `/redeem-idempotent` skip ("no once_only rule and DANY_RACE_BODY not set"). Config substitui env global.

## 14c/d — FlowSkip
- `VerificationClass::FlowSkip` (High, `WriteObject` "state change without flow").
- Rule kind `flow` com `requires` (pré-requisito declarado).
- `verify_flow_skip`: POST direto no endpoint; 2xx → Confirmed ("flow not enforced"); 4xx → Inconclusive ("flow enforced").
- Harness 14d: `/checkout/pay` CONFIRMED (200 sem chamar `/cart/add`), `/checkout/pay-safe` Unresolved (409). Sensibilidade + especificidade limpas.

## 15/15b/15c/15d — Sqli→AuthBypass, 3-hop, bugs de chain
- **15**: Sqli→AuthBypass provado end-to-end — `chain:auth_bypass @ /protected` req=`db_read` parent=sqli_finding, edges=1, chains=1 [Sqli, AuthBypass].
- **15b**: 3-hop `Sqli→AuthBypass→XSS` via 3 estágios de `hunt` (classes em separado, senão ordering quebra). Chain de 3 elos, 2 edges.
- **15c fix** (2 bugs reais que o 3-hop expôs):
  1. `ensure_chain_for` hardcoded `Severity::High` — agora recalcula como **pior finding da chain** (Critical > High > Medium > Low).
  2. Ordering quebrava single-hunt: `ensure_chain_for` agora **funde chains sobrepostas** (se current e parent em chains diferentes → merge; se só current → prepend parent). Re-aponta `chain_edges` da chain absorvida, deleta absorvida.
- **15d**: 2 campanhas — A (multi-stage) e B (**single hunt** `sqli,auth-bypass,xss`): ambas PASS — 1 chain, 3 findings, `critical`, 2 edges. **Merge provado** (antes dava 2 chains separadas).

## Suítes finais
- Rust: **63 passed, 0 failed, 1 ignored**.
- Python: 495 OK.
