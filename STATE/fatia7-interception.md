# Fatia 7 — interception pre-dispatch (parcial)

- Implementação: `dany/src/browser.rs` instala `Fetch.enable` e `enable_request_interception` antes de navegar. Requests só continuam se scheme e origin coincidirem com o manifesto e HTTP for loopback; outros são `BlockedByClient`. O contador sanitizado `blocked_requests` é persistido no artefato.
- `DANY_CHROME_PATH=/usr/bin/chromium` é usado no ambiente documentado em `STATE/fatia7-env.md`.
- Verificação observada: `cargo check --manifest-path dany/Cargo.toml` passou após tipagem do callback.
- **Não executado/não aceito:** teste local A/B/C e bypass; faltam comandos/fixtures implementados para conduzir `dany browse` contra três servidores controlados nesta sessão. Assim B/C=desconhecido, evento runtime não confirmado e bypass não provado. O wiring usa o callback ativo no módulo, mas não substitui o teste de bypass exigido.
- Não declarar zero-leak nem critério 2 aceito. Próximo passo necessário: adicionar fixture harness local e provar contagens + bypass.
