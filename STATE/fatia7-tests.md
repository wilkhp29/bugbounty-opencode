# Fatia 7 v6c — testes executados

- `cargo test --manifest-path dany/Cargo.toml`: 48 passed, 0 failed, 1 ignored (49 listados).
- `python3 -m unittest discover -s scripts -p 'test_*.py'`: 489 tests, OK.
- A suíte Python atual não chega ao baseline informado de 497; não atribuir nem ocultar essa diferença. Saída contém testes de auditoria e demais testes presentes nesta árvore restaurada.
- `cargo check --manifest-path dany/Cargo.toml`: passou antes dos testes.
