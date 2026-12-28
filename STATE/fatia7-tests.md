# Fatia 7 — testes executados

- `DANY_CHROME_PATH=/usr/bin/chromium cargo test --manifest-path dany/Cargo.toml`: 39 passed, 0 failed, 1 ignored (40 enumerados). Rodado antes das últimas alterações de interception; não é resultado final da árvore atual.
- `python3 -m unittest discover -s scripts -p 'test_*.py'`: 495 passed, 46.118 s. Rodado após a alteração de interception no Rust, mas não valida integração browser.
- `DANY_CHROME_PATH=/usr/bin/chromium cargo check --manifest-path dany/Cargo.toml`: passou após integração, antes de remover import não utilizado.
- Headless: código chama `LaunchOptionsBuilder::headless(true)`, porém nenhum teste local verificou ausência de janela; não marcar critério 7 como provado.
- Audit: grep direcionado não encontrou tratamento para browser/CLIENT_CONFIRMED/blocked_requests em `scripts/audit_report.py`; critério 8 ausente.
- Necessário rodar cargo test novamente na árvore final e construir testes de browser/audit.
