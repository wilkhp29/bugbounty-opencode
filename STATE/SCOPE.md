# SCOPE.md — Run 5 autorização explícita

## TARGETS
- http://localhost:3000
- Allowlist exata: localhost:3000

## MODE / BUDGET
- Mode: BB (black box)
- Budget: conforme run atual; operações destrutivas: nenhuma
- Complex-B em BB: blocked-por-modo, 0 budget

## AUTORIZAÇÃO

### AUTORIZADO
- Criar objeto **novo test-owned** via endpoint ordinário: conta, basket, feedback, address, item de carrinho.
- POST/PUT/DELETE somente em objeto test-owned criado nesta run.
- Usar as contas test-owned preexistentes do baseline, após validar identidade via whoami.
- Se credenciais/identidade não validarem, criar 2 contas test-owned novas (criação autorizada acima).

### PROIBIDO
- Modificar ou apagar objeto preexistente de outro usuário, catálogo, outro tenant ou outro admin.
- Operação irreversível: reset de senha de conta existente, delete de recurso compartilhado, pagamento.
- Qualquer mutação cujo objeto não tenha sido criado nesta run e cuja propriedade test-owned não foi validada.

### DÚVIDA DE REGRA
- NÃO executar a operação.
- Registrar em ledger `blocked_por_regra_duvidosa` incluindo o trecho exato da regra que gerou dúvida.
- Continuar com hipóteses cuja autorização é clara.
- Nunca "fazer e depois parar".

## LAB_AUTHORIZATIONS — Run 14

- Origem: operador nesta conversa; timestamp de registro: 2026-12-28T11:35:00-03:00 (horário local aproximado; registro após o Path Check).
- Escopo restrito ao lab `http://localhost:3000` e a contas/objetos test-owned criados nesta run.
- Autorizado: criar contas test-owned, inclusive `role=admin`, via POST `/api/Users`; payloads SQLi/NoSQLi em login/busca apenas para leitura; criar basket items, addresses, feedbacks e complaints test-owned se aplicável; reset de senha somente em conta test-owned criada nesta run; mass assignment em conta test-owned e validação de capacidade apenas por operação read-only inofensiva; testes stored/reflected/DOM XSS e CSRF em objetos test-owned com browser headless; scoreboard `/api/Challenges` apenas como medição pós-probe em targeted/scored ou pós-run em blind.
- Não autorizado: modificar/deletar objetos preexistentes de outros usuários; brute force/DoS; enumeração massiva de IDs fora de objetos test-owned/canário; pagamento real.
- Todas as restrições gerais abaixo e os limites de budget/regras do operador continuam aplicáveis.

## LAB_AUTHORIZATIONS — Run 16

- Origem: operador nesta conversa; timestamp: 2026-12-28T11:55:00-03:00 (registro local).
- OPÇÃO ESTRITA confirmada; mutação de preexistente proibida.
- Somente contas/objetos test-owned criados nesta run poderão ser alterados. O restante de LAB_AUTHORIZATIONS da Run 14 continua subordinado a esta restrição mais estrita.

## SCOPE_DECISION
- SCOPE_DECISION: ESTRITA
- Origem: operador, Run 23.
- Timestamp: 2026-12-28 (data da sessão; horário não medido).

## REGRAS DE TESTE
- Sanitização obrigatória antes de RAG/Turso/provedor.
- Finding só com oracle + controle + identidade + impacto + reprodução.
- Toda browse_* via `bb_browse_gate.py`; chamada direta = violação.
- Público-por-design (catálogo, CAPTCHA com answer, feedback público) = classe B, 0 budget; não gerar candidate.
- Classe A exige oracle observável + superfície triggerable + não-público-por-design.
- STATE/ é fonte de verdade.

## SCOPE_DECISION
- SCOPE_DECISION: ESTRITA
- Origem: operador, Run 23.
- Timestamp: 2026-12-28 (data da sessão).
