# Mapeamento retrospectivo — Run 13 (medição apenas)

Scoreboard ao início e ao fim: 10/118. IDs/nome observados no serviço: 4 Admin Registration; 20 DOM XSS; 27 Error Handling; 45 Login Admin; 60 Password Strength; 63 Privacy Policy; 67 Repetitive Registration; 75 Score Board; 87 View Basket; 101 Bonus Payload. Snapshot: `STATE/benchmark-run13-before.json` e `STATE/benchmark-run13-post.json`.

| finding_id (probe Run 12) | endpoint | método / classe | impacto demonstrado | challenge correspondente | solved? | motivo |
|---|---|---|---|---|---|---|
| run12-scored-bola-ee79529b43 | `/api/BasketItems/{id}` (canário id 39) | GET / BOLA | A leu item test-owned privado de B com marcador de dono; controles B-own, A-own e anônimo preservados | Nenhum direto. `View Basket` (87) é semanticamente próximo, não prova equivalência | 87 solved | O read cross-account não mudou o estado do scoreboard; challenge de visualização normal não expressa necessariamente autorização cruzada |
| run12-scored-bola-e747bcef25 | `/rest/basket/{id}` (canário bid 10) | GET / BOLA | A leu basket test-owned de B, inclusive owner marker/Products; controles pareados | `View Basket` (87), relação temática apenas | 87 solved | O scoreboard já registra visualização, mas o objeto/ator do teste não provocou trigger adicional; não inferir que o challenge cobre BOLA |
| run12-scored-sensitive_data-10c7d9338a | `/api/Users` | GET / exposição de dados autenticada | A/B listaram usuários com campos privados; anônimo recebeu 401 | Nenhum correspondente confirmado. `Admin Registration` (4) e `Login Admin` (45) não equivalem a enumeração | 4 e 45 solved | Leitura de coleção autenticada não satisfaz requisito de desafio identificado; sem trigger de challenge |

Proveniência: evidências persistidas contemporaneamente em `/tmp/opencode/run12-scored/evidence/` com os três nomes de probe acima. Esta tabela é mapeamento posterior, sem geração/alteração de hipóteses. Os nomes semânticos de desafios não bastam para afirmar causalidade; associação marcada como próxima não é correspondência comprovada.
