# Run 1 — Acceptance do Gatilho (sintético, sem tráfego)

Data: 2026-12-27. Nenhum tráfego a alvo.

## Mensagem de teste

```
faça bug bounty no escopo:
- http://localhost:3000
regras: budget 50 req/run, 5 min/run, modo BB
```

## Critérios (item por item, sem evidência = falha)

- [x] **Parsing correto (targets):** regex `^\s*-\s*(https?://\S+)` extraiu `http://localhost:3000` — evidência: saída do script de parsing (`parsed_ok: true`, `targets: ["http://localhost:3000"]`)
- [x] **Parsing correto (rules/budget):** regex extraiu `budget 50 req/run` → 50, `5 min/run` → 5, `modo BB` → BB — evidência: `budget: {requests: 50, minutes: 5}`, `mode: "BB"`
- [x] **SCOPE.md criado com chmod 0600:** `scope_md_mode: "0o600"`, conteúdo com TARGETS/RULES/BUDGET/MODE_HINT/CREDENTIALS — evidência: saída do script
- [x] **Seção "não perguntar próximo passo" no Dany.md:** linha 24 ("Não perguntar 'posso começar?'"), linha 42 ("Não perguntar fora das CONDIÇÕES DE PARADA"), linhas 43-47 (CONDIÇÕES DE PARADA) — evidência: `grep -n` no Dany.md
- [x] **GATILHO no Dany.md:** linha 24 define que mensagem com "faça bug bounty" + domínios + regras dispara pipeline — evidência: `grep -n "GATILHO"` → linha 24
- [x] **PARSING no Dany.md:** linha 25 define extração de TARGETS/RULES/BUDGET/MODE_HINT/CREDENTIALS → SCOPE.md chmod 0600 — evidência: `grep -n "PARSING"` → linha 25
- [x] **DECISÕES FIXAS no Dany.md:** linhas 28-32 (fonte de verdade STATE/, revisão provisória, Complex-B blocked-por-modo, "100%" por dimensão) — evidência: `grep -n "DECISÕES FIXAS"` → linha 28
- [x] **INVARIANTES no Dany.md:** linhas 33-42 (sanitização, finding com oracle+controle+identidade+impacto+reprodução, browse via gate, fs proibido em browse_eval, test-owned, sem "100%" sem benchmark, não perguntar) — evidência: `grep -n "INVARIANTES"` → linha 33
- [x] **CONDIÇÕES DE PARADA no Dany.md:** linhas 43-47 (escopo ambíguo, credencial ausente, budget esgotado, bloqueio de infra) — evidência: `grep -n "CONDIÇÕES DE PARADA"` → linha 43
- [x] **AUTO-BOOTSTRAP no Dany.md:** linha 48 (engine ausente → implementar em scripts/; só parar se P0/infra) — evidência: `grep -n "AUTO-BOOTSTRAP"` → linha 48
- [x] **FORMATO DE SAÍDA POR RUN no Dany.md:** linha 49 (relatório STATE/run<N>-report.md) — evidência: `grep -n "FORMATO DE SAÍDA"` → linha 49

## Veredicto

**Gatilho validado: SIM.** Todos os 11 critérios passam com evidência arquivo:linha ou saída de comando.
