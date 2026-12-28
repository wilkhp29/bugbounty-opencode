# Session wiring — Run 15

- Caminho ativo comprovado: `scripts/run15_targeted.py` importa `Session` de `bb_session`, instancia `Session(BASE, STATE)` em `main()`, e chama `create_account`, `create_canary`, `request`, `record_probe`, `save_identities` e `close`.
- Prova runtime: execução do runner completou 20 requests, criou A/B, leu canário, executou o registro via `EvidenceRecorder.persist` e produziu `STATE/evidence/run15-bola-basket-item-cross-account.json` com `confirmed_ok=true` após validação direta do contrato.
- Bypass: `test_bypass_session_probe_fails` remove `bb_session` de importabilidade e confirma que o caminho alvo falha no import; 9/9 testes unitários passam. Isso demonstra dependência do runner no helper em teste isolado.
- Gate browse: runner HTTP não usa browse/browser, então gate browse não aplicável; não houve dispatch browser.
- Limitação: este bypass valida dependência de módulo, não desliga uma instância do helper durante a requisição; sem o helper a operação falha antes de qualquer request. Nenhum provider/RAG foi chamado.
- Sanitização/segredos: evidence/ledger foram sanitizados pelo `bb_evidence`; tokens não aparecem no arquivo identities. Runner limpa memória em `finally`.
