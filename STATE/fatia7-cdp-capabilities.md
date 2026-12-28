# Fase 0c — capacidades CDP

Crate local: `/home/wilkhp29/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/headless_chrome-1.0.22`

| Capacidade | Evidência (arquivo:linha) | Veredito |
|---|---|---|
| Fetch interception | `src/browser/tab/mod.rs:1292-1315` (enable), `:352-390` (evento e decisões) | disponível |
| Interceptor por chamada | `src/browser/tab/mod.rs:104-126`, `:1314-1320` | `enable_request_interception` |
| CDP tipado/raw | `src/browser/tab/mod.rs:512-519`; `src/browser/transport/mod.rs:125,185-201` | `call_method` tipado + Transport público no crate |
| Cookies | `src/browser/tab/mod.rs:1639-1662` | `Network::SetCookies` |
| Dialogs | `src/browser/tab/dialog.rs`; `src/browser/tab/mod.rs:1936-1937` | API de dialog; evento exato ainda requer inspeção |
| Events console/network | `src/browser/tab/mod.rs:1403,1444` e event handler `:306-352` | runtime/log/network events; mutation pode ser instrumentada por page JS |

**Veredito: A.** `headless_chrome 1.0.22` implementa Fetch interception diretamente; sem migração nem socket CDP paralelo.
