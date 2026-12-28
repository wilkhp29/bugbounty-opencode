# Contrato BOLA — Run25

Implementado no código local e validado por testes unitários (não é live acceptance).

- Os shapes persistidos são allowlisted para `id`, `BasketId`, `ProductId`, `UserId` e `quantity`.
- O writer inclui o shape recebido em `paired_responses.a_on_b` e compara marker de ownership com o shape. Sem marker, o wrapper não pede verdict confirmed e retorna unresolved.
- Testes focais adicionados para basket/item: persistência do marker, ausência do marker sem confirmação, allowlist do shape e forwarding pelo wrapper.
- `python3 -m unittest scripts.test_run23_wrappers -v`: 15/15 OK.
- Suíte Python ampla depois das alterações: 487/487 OK.
- `cargo test`: última execução antes dos testes novos, 37 passed, 0 failed, 1 ignored; as mudanças posteriores foram somente em Python.

Limite: os testes verificam writer e wrapper com sessão fake; ainda não provam que a resposta HTTP autenticada de A sobre canário de B contém `BasketId/UserId`, nem a prova semanticamente necessária de impacto. Live acceptance permanece necessária antes de qualquer confirmação.
