# Quantity diagnostic — Run 19

Artefato Run18 `STATE/evidence/run18-business_logic-negative-quantity.json`: POST `/api/BasketItems`, `ProductId=1`, `quantity=-1`, BasketId registrado somente como `[TEST_OWNED]`; status 500. O corpo cru não foi preservado e não pode ser reconstruído. `negative_read` foi status 0, sem id de item no artefato. Controle normal `quantity=1` teve leitura 200.

A leitura exata de item não foi executada: ID test-owned ausente e credenciais Run18 descartadas; inventar/substituir um ID violaria a regra de typed IDs. Não reenviar quantidade negativa. Classificação: unresolved, não validation/tested-negative e não candidate de erro confirmado; body/error category indisponível. Nenhum 500 tratado como finding.
