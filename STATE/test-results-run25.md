# Resultados de testes — Run25 (checkpoint interrompido)

Política citada: **shell de dev/test permitido; shell arbitrário proibido** (`STATE/shell-policy.md`).

- `cargo test` em `dany/`: 37 passed, 0 failed, 1 ignored; processo terminou com sucesso.
- `python3 -m unittest scripts.test_run23_wrappers -v`: primeira execução 7 passed/1 failed; após corrigir o fixture de teste para incluir o shape mínimo de propriedade e os controles, a execução focalizada passou 8/8.
- `python3 -m unittest discover -s scripts -p 'test_*.py'`: 480 passed, processo terminou com sucesso. Atenção: mudanças posteriores no filtro de shape do basket foram feitas após essa suíte; ainda precisam de reexecução.

Não houve live acceptance BOLA, autopilot/wiring test, tráfego de rede, validação de sensitive-data, nem testes das fatias 15–18. A execução total não está verde até repetir as suítes após as últimas mudanças e executar os testes de aceitação faltantes. Nenhuma métrica de finding pode ser inferida destes testes.
