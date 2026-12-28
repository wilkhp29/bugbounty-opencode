# Targeted Run 15

Scoreboard antes/depois: **10/118 → 10/118**, nenhum challenge novo. Snapshots `STATE/benchmark-run15-before.json` e `STATE/benchmark-run15-after.json`.

Lote executado: 20 requests, 0.24 s, com duas contas novas (IDs sanitizados 53 e 54), um basket item sintético novo do principal B (ID 47) e leituras pareadas: A sobre B=200; B sobre próprio=200; A sobre próprio=200; anônimo=401. Evidência gravada no ato e validada pelo contrato: `STATE/evidence/run15-bola-basket-item-cross-account.json`, SHA-256 `78ea8adce80b61538432bb2f747946c320a08ee6617b3b81898e8933f855fac2`, `confirmed_ok=true`. Repro mínima: `GET /api/BasketItems/47` como A→200; B→200; A no item próprio→200; anônimo→401. O objeto usado é novo e test-owned.

Veredito: confirmado por oracle pareado e identidade distinta, impacto limitado à leitura do item sintético de outro principal. Não moveu scoreboard: challenge View Basket (87) já estava solved, mas essa proximidade temática não prova trigger específico. Outros desafios não foram movidos.

Não executados nesta run: login SQLi, role admin/mass assignment, reset, business logic, XSS, CSRF e clickjacking. A execução limitada não implementa seus contratos positivos/negativos completos; não registrar esses itens como tested-negative. CAPTCHA fora do budget/classe. Não há replay de PoC adicional nesta fase; confirmação saiu da mesma execução pareada.
