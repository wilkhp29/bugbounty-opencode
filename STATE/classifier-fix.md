# Fase 0 — modelo de autorização e correção do classifier

Data: 2026-12-28. Projeto: `/home/wilkhp29/workroot/bugbounty-opencode`.

## 0a. Regra de autorização explícita

Adicionado em `STATE/SCOPE.md` e em `/home/wilkhp29/.config/opencode/agents/Dany.md`:

- **Autorizado:** criar objeto novo test-owned por endpoint ordinário; POST/PUT/DELETE apenas em objeto test-owned criado nesta run; reutilizar contas test-owned existentes após validar identidade.
- **Proibido:** alterar/apagar objetos preexistentes de terceiros, catálogo, tenant ou admin; reset de senha de conta existente, exclusão de recurso compartilhado e pagamento.
- **Dúvida:** não executar; registrar `blocked_por_regra_duvidosa` e trecho literal da regra; continuar hipóteses claramente autorizadas.
- Classe B em BB = `blocked-por-modo`, 0 budget; superfície pública-por-design não gera candidate.

Validação do parsing de `STATE/SCOPE.md`: `bb_scope_enforcer.py` extraiu `http://localhost:3000`; allowlist resultante `localhost:3000`. Marcadores de autorização presentes. O parser existente valida targets, não semântica livre das regras; por isso a regra está estruturada em seções explícitas e sua presença foi verificada.

## 0b. Classifier corrigido

Arquivos:
- `scripts/bb_classifier_ab.py`: classe A requer oracle observável + superfície triggerable + `public_by_design=false`. Classe B em BB sempre retorna `budget_ok=false`, `max_requests=0`; distingue bloqueio de modo de público-por-design.
- `scripts/bb_loop.py`: passa os oracles às hipóteses, registra bloqueios em `blocked.jsonl` e não despacha ações com `budget_ok=false`.
- `scripts/test_classifier_ab.py`, `scripts/test_loop.py`: expectativas atualizadas; testes novos para CAPTCHA público e IDOR autenticado.

Observação importante: não bastava mudar o classificador; o loop antigo atribuía classe A/B antes da classificação e não fornecia os campos do oracle. Isso fazia os testes de loop falharem depois da primeira correção. O gerador foi atualizado para fornecer os campos; suíte integrada passou.

## 0c. Contas existentes e identidade

As duas contas test-owned do baseline foram reutilizadas; nenhuma conta nova criada. Login e leitura do próprio registro via `GET /api/Users/{id}` foram feitos após gate `proceed`. Resultado sanitizado:

| Conta | Login | Identidade validada |
|---|---:|---|
| canary 1 | 200 | sim; ID/email esperados |
| canary 2 | 200 | sim; ID/email esperados |

Não foram gravados tokens neste relatório. Esta validação só comprova identidade das contas; não é teste BOLA/IDOR entre elas.

## 0d. Gatilho simulado / parsing

Entrada simulada: “faça bug bounty no escopo: http://localhost:3000 regras: criar test-owned autorizado, modificar preexistente proibido”. Resultado:
- target extraído: `http://localhost:3000`;
- allowlist: `localhost:3000`;
- modelo de autorização presente no `STATE/SCOPE.md` gerado;
- política de dúvida e ledger registrados.

O teste executou o loader/parser real de targets e verificou os marcadores no arquivo. Não foi uma chamada end-to-end ao agente Dany nem uma prova de parsing semântico por LLM.

## 0e. Testes A/B

Executados pela CLI real `bb_classifier_ab.py --mode BB`:

1. **GET `/rest/captcha`**, declarado CAPTCHA público-por-design → classe B, `budget_ok=false`, `max_requests=0`, reason `public-by-design: no candidate/budget`.
2. **Hipótese de IDOR em item de basket test-owned**, oracle positivo/controle explícitos, identidade validada e superfície concreta → classe A, `budget_ok=true`. Foi somente teste de classificação; nenhum probe IDOR foi enviado nesta fase.

## Verificação final

`python3 -m unittest discover -s scripts -p 'test_*.py'`: **301 testes OK**.
`STATE/SCOPE.md` deve permanecer com permissão 0600; artefato deste relatório também 0600.

## Limites / correções futuras

- O loop usa heurística de rota para marcar `/products`, `/captcha` e `/feedbacks` como público-por-design. Em outros endpoints, o gerador da hipótese precisa declarar `public_by_design`/`public_kind`; ausência de evidência pública não deve ser inferida só pelo nome.
- O classifier verifica presença de identidade validada no exemplo de hipótese? Não: a identidade é pré-condição operacional para probe IDOR, não critério intrínseco da classe. A validação das duas contas foi executada separadamente antes de qualquer teste autenticado.
- `blocked_por_regra_duvidosa` está definido no SCOPE, mas esta fase não encontrou operação ambígua e portanto não criou registro desse tipo.
