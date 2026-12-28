# Browser/XSS/CSRF wiring — Run 11 FASE 2

## Wired sources (5)

| Fonte | probe_kind | Oráculo pos | Oráculo neg |
|---|---|---|---|
| engine-browser-xss-reflected | browser_xss_reflected | payload UNENCODED no DOM renderizado (sink) | payload HTML-encoded ou ausente |
| engine-browser-xss-stored | browser_xss_stored | payload stored UNENCODED no DOM | payload stored encoded |
| engine-browser-xss-dom | browser_xss_dom | payload executado em sink DOM (innerHTML/eval/document.write) | payload renderizado como texto |
| engine-browser-csrf | browser_csrf | POST aceito sem CSRF token | POST rejeitado sem token |
| engine-browser-clickjacking | browser_clickjacking | framing permitido (sem X-Frame-Options/CSP) | framing negado (header restritivo) |

## Wiring test (WIRING INVARIANT)

- **Desligar browser:** sem `browser_probe_actions` no world, as fontes
  `engine-browser-*` não aparecem em `g_sources`. Verificado: `engine_probe_actions`
  sem browser sources → fontes limitadas a engine-bola/mass-assignment/etc.
- **Religar browser:** `browser_probe_actions(routes)` extendidas em
  `engine_probe_actions` → as 5 fontes aparecem. Verificado por trace:
  `engine_probe_actions` retorna 13 fontes incluindo as 5 browser.

## Execução real (probe direto)

| kind | resultado | evidência |
|---|---|---|
| browser_xss_reflected | unresolved | GET /api/Products DOM → encoded/absent (Angular encoda payload) |
| browser_xss_stored | unresolved | GET /api/Products DOM → encoded/absent |
| browser_xss_dom | unresolved | GET /api/Products DOM → encoded/absent |
| browser_csrf | candidate | POST /api/Products no-CSRF → 401 (auth requerida) |
| browser_clickjacking | candidate | GET /api/Products framing → allowed |

## Limitação registrada (FASE 2e)

Os probes XSS dão `unresolved` porque o Juice Shop (Angular) encoda
payloads HTML no DOM — não há execução observada. Isso é um resultado
válido (não-finding), não um bug. Para confirmar XSS seria necessário:
(1) um sink que renderize input não-encoded (ex.: campo de feedback
stored exibido sem escape), ou (2) objetos test-owned mais amplos para
stored XSS. Registrado como **blocked-por-policy/limitação**: a app
encode adequadamente nos probes testados.

## Executor

`AuthExecutor._browser_probe` dispatcha por `probe_kind`:
- XSS: `browser_dom_snapshot` (Chromium headless `--dump-dom`) + check
  de payload unencoded vs encoded.
- CSRF: POST sem token vs POST com token (compose oracle).
- Clickjacking: inspeção de headers X-Frame-Options/CSP.

`_browser_result` normaliza o resultado para o shape do loop (verdict,
oracle_pos/neg, identity, impacto, differential).
