# Fatia 7 — validation browser (bloqueado)

- Verificação de código: `Command` não contém `Confirm` nem modelo/template `validation`; não há campo `validation: browser` nem tipo `CLIENT_CONFIRMED` no ledger. O evento atual `FindingConfirmed` não é prova de integração browser.
- Testes de confirm sem artifact, com artifact e normal HTTP não puderam ser executados: interface correspondente ausente.
- Estado tipado/evidência browser não aceito. Referência: `dany/src/main.rs` enum `Command`, `EventKind`, e handler de Browse/XssCheck.
