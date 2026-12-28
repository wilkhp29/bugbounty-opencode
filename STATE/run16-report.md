# Run 16 — relatório parcial

Data 2026-12-28. Escopo local `http://localhost:3000`. Path check OK; PWD=PROJECT_ROOT e hash de Run12 `0b74c6b211b743ca4bc44fbada6b1ba0e4e5d185fbc9528c35582e6156bd4cea`, `STATE/path-check.md`. Decisão do operador OPÇÃO ESTRITA registrada em `STATE/SCOPE.md` e `STATE/run16-plan.md`: nenhuma mutação de preexistente.

## Contratos e testes sintéticos

`bb_probes.py` contém classificadores sintéticos para login_sqli, admin_registration, reset_password_test_owned, business_logic_quantity, xss_browser, csrf_browser e clickjacking. `test_bb_probes.py`: 21/21 testes (3 por classe) passaram. Isto valida apenas lógica sintética, não os oráculos reais, wiring de browser, nem evidencia probes HTTP dessas classes.

Runner `scripts/run16_targeted.py` usou `Session` e persistiu evidência no ato via EvidenceRecorder. Vinte requests seriais, A/B IDs 55/56 e canários novos. Finding: BOLA em basket item sintético de B, A 200 / dono B 200 / A próprio 200 / anon 401; evidência `STATE/evidence/run16-bola-c703e63f91.json`, contract valid/confirmed_ok true. Impacto limitado ao item sintético. Request log sanitizado em `STATE/run16-requests.json`.

## Benchmark e classes

Scoreboard **10/118→10/118**, sem challenge novo. `View Basket` ID 87 já estava solved; não há correspondência causal provada. Snapshots `STATE/benchmark-run16-before.json` / `after.json`; detalhes `STATE/run16-targeted.md`.

Login SQLi, admin registration, reset de senha test-owned, business logic quantity, XSS/browser, CSRF/browser e clickjacking ficaram **deferidos/não testados**, não negativos. Os classificadores sintéticos existem, mas o runner não possui request/oracle/browser/state-control específico para essas classes. Nenhuma mutação de preexistente foi feita; nenhum payload de login/reset/XSS foi enviado. A restrição estrita foi respeitada.

## Scored/Blind, provider e generalização

Scored e blind Run 16 não executados; o targeted foi parcial e parou após o lote mínimo. As métricas Run12 permanecem: scored 55/3 findings; blind 55/3; targeted 63/3, separadas e não agregadas. Provider não chamado por falta de inventário de modelo local; rule continua principal (`blocked-por-provider`). Generalização `blocked-por-segundo-lab`, sem alvo adicional no SCOPE. RAG/novelty/memory skips não executados nesta run.

## Invariantes e limitações

Sem browser dispatch, gate browse não aplicável. Evidence contract validado. Contagem request-local disponível no arquivo de requests; sem afirmação de precisão geral. Cobertura não completa; nenhuma PoC rerun/revisão independente nesta run. Sanitização preservou apenas campos mínimos necessários e identidades sintéticas; não há tokens/senhas nos artifacts.

Nota ofensiva: apenas contas e canários novos; sem brute force, DoS, reset, pagamento ou operação em registro anterior. Próximo passo DECLARADO: implementar e testar wiring/end-to-end de cada contrato classe por classe, incluindo browser gate para browser probes, antes de qualquer tráfego; manter rule principal e não iniciar scored/blind até haver coverage matrix e budget dedicado.
