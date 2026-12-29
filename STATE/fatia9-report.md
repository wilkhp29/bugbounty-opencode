# Fatia 9 — mais classes no hunt (parcial/provado)

Data: 2026-12-28. Escopo: harness localhost.

## 9a — class_tag estendido + query-strip em 3 verifiers
- class_tag agora cobre Xss, Bola, OpenRedirect, AuthBypass, InfoLeak, Sqli, Ssrf.
- verify_open_redirect, verify_sqli, verify_ssrf passaram a strippar query do path antes de acrescentar `?param=` (mesmo bug do XSS, agora corrigido nesses três).
- Teste unitário `class_tag_recognizes_fatty9_classes`.

## 9b — harness 4 classes (XSS, BOLA, OpenRedirect, InfoLeak)
- Campanha `fatia9-hunt-classes2`: findings=2 (OpenRedirect `/redir`, InfoLeak `/error`), AuthBypass skipado (auto-gen desligado), negativos unresolved.
- Bug exposto: verify_auth_bypass antigo confirmava qualquer rota pública (anon==authed 200 body igual). Produziu 3 FPs em /login, /error, /redir.

## 9d — AuthBypass refatorado + reincluído no hunt
- `dispatch_with_headers` extraído; `dispatch` virou wrapper; `dispatch_get_with_headers` exposto.
- `verify_auth_bypass` agora:
  1. exige 1 principal verificado (sem isso → Inconclusive);
  2. rejeita rotas públicas (anon==authed 200 mesmo body → Inconclusive com motivo explícito);
  3. exige baseline authed=200 (senão Inconclusive);
  4. tenta 9 header tricks + 4 path tricks no anon;
  5. confirma só quando algum trick devolve body idêntico ao do authed.
- Hunt arm de AuthBypass re-ativado (exige verified_principals>=1).
- Teste unitário `auth_bypass_requires_verified_principal`.
- Harness `/protected` (authed=200, anon=401, X-Forwarded-For bypassa) → CONFIRMED com "BYPASS via: X-Forwarded-For:127.0.0.1"; `/public` → Unresolved ("Public route").

## Estado das classes no hunt
| Classe | Oráculo | Auto-gen | Status |
|---|---|---|---|
| Xss | payload literal sonda+rerun, ausente no baseline | sim | ✅ provado 8b |
| Bola | 2 principals 200 mesmo body + anon ≠ 200 | sim (≥2 principals) | ✅ provado 8b |
| OpenRedirect | 3xx + Location com evil.invalid | sim | ✅ provado 9b |
| InfoLeak | stack_trace_like no body | sim | ✅ provado 9b |
| AuthBypass | authed=200 + anon≠200 + trick devolve body authed | sim (≥1 principal) | ✅ provado 9d |
| Sqli | boolean pair (+extração em active_probing) | sim | ⏸️ 9c |
| Ssrf | metadata marker no body | sim | ⏸️ 9c |

## Limitações declaradas
- AuthBypass: tricks só cobrem headers/paths conhecidos; sem method trick (HEAD/OPTIONS), sem session swap, sem path normalization avançada (`//admin`, `/admin/.`). Sem negative control do trick (se servidor sempre responde ao header, confirmaria mesmo sem bypass real — mitigado por body_matches_authed).
- Sqli e Ssrf ainda não exercitados em harness.

## Suítes
- Rust: 51 passed, 0 failed, 1 ignored.
- Python: 495 OK (baseline anterior).
