# Fatia 7 v7 — Gate 7 PROVADO (headless via navigator.userAgent)

Data: 2026-12-28. Comando: `dany-runtime browse <campanha v5> http://127.0.0.1:36025/` com `DISPLAY`, `WAYLAND_DISPLAY` e `DANY_CHROME_PATH` removidos do ambiente; servidor HTTP efêmero em 127.0.0.1:36025.

- Exit: 0.
- Chromium selecionado: /usr/bin/chromium (fallback; wrapper shell — argv não confiável).
- Sinal autoritativo: `navigator.userAgent` contém `HeadlessChrome` (via CDP `tab.evaluate`).
- Best-effort argv: 1 entrada capturada; não é mais gate.
- Artefato: `campaigns/fatia7-v5-verified/0123b308-f22b-419f-a6a4-50694c50d48b/STATE/evidence/browser-048647af-edb6-4b6c-ab83-e6d0b7a8eadb.json`
- SHA-256: `cf528fba0bae14573050181d1908d5de196913d188f9e67a8e5f63aeafd482b5`
- Campos observados: `chromium_headless=true`, `client_confirmed=false` (página benigna, sem canary/callback), `blocked_requests=0`.

## Correção aplicada
Gate anterior falhava porque `/usr/bin/chromium` é wrapper POSIX shell (`#!/bin/sh`) e o PID/argv de `/proc` não reflete o executável efetivo. Substituído por verificação de UA; `/proc` scan mantido apenas informativo. Sem campos novos em `BrowserArtifact` (literais de teste em `main.rs` preservados).
