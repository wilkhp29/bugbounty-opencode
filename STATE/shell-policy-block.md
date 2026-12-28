# Ações bloqueadas — fechamento BOLA Run25

- Data: 2026-12-28.
- Ação não executada: live acceptance dos wrappers contra `localhost:3000` e snapshot de scoreboard. Embora os drivers estejam na allowlist do operador, o contrato dos wrappers ainda tem lacuna: o helper pode identificar resposta cruzada via leitura própria, mas o `A-on-B` precisa de sessão autenticada A explícita; além disso, basket wrapper mistura leitura de Products com marker de basket e a prova real ainda não foi observada. Dispatch antes de corrigir/validar isso pode criar fixtures sem oracle adequado e gerar evidência inválida.
- Ação não executada: autopilot wiring test. O autopilot só despacha classes `ready`; registry não tem classes prontas e executar isso não provaria o wiring dos wrappers em escopo estrito.
- Nenhuma request HTTP foi enviada nesta etapa; nenhum objeto foi criado ou alterado.
- Próxima ação segura: corrigir e testar a semântica A-on-B em cada wrapper; só então executar uma acceptance serial por classe com até 30 requests e gravar cada request/status no ledger. O escopo ESTRITA permanece.
