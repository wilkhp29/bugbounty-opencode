# Diagnóstico da regressão BOLA — Run25 (parcial)

## Comparação de evidência

- Run16 `STATE/evidence/run16-bola-c703e63f91.json`: verdict registrado como confirmed, identidade A/B distinta (`55`/`56`), controle anônimo 401 e `owner_marker=23` presente dentro da resposta A-on-B (`BasketId=23`). A evidência guardou shape mínimo com `id`, `BasketId`, `ProductId` e `quantity`.
- Run23 basket `STATE/evidence/run23-bola_basket-eb39de082c.json`: respostas pareadas de A/B/anon (200/200/401) e `Products` presente, porém `owner_marker` no topo foi null; o marker declarado dentro de `response_evidence.paired_responses.a_on_b` não estava no campo top-level esperado pelo validator. Resultado final candidate com downgrade `bola:missing_owner_marker`.
- Run23 item `STATE/evidence/run23-bola_basket_item-cf5142014f.json`: identidade validada, A/B/anon status 200/200/401, mas IDs de usuário 78/79 foram confundidos com marker do objeto. Não houve shape real A-on-B capturado. O helper `Session.create_canary` originalmente retornava status e presença textual, não os campos mínimos sanitizados da leitura cruzada.

## Portão semântico

`confirm_differential` em `scripts/bb_finding.py:94-100` confirma BOLA com status positivo bem-sucedido e controle negado. O contrato de evidência em `scripts/bb_evidence.py:243-300` exige pares A-own/A-on-B/B-own/anon, sucesso nas três leituras autenticadas, negação anon, identidade, `owner_marker` presente e contido no A-on-B, IDs atacante/dono distintos e impacto. O status diferencial sozinho não satisfaz o contrato de evidência.

## Mudança local

O helper agora retorna shape allowlisted (`id`, `BasketId`, `ProductId`, `UserId`, `quantity`) das leituras do canário. Wrappers passam marker semântico do objeto (basket ID do dono para item/basket) e shape A-on-B para a evidência; o writer só dá verdict confirmed quando esse marker está no shape capturado. Os unit tests fake foram ajustados para carregar shape controlado.

## Limites e estado

Causa confirmada na evidência existente: falha de coleta/encaminhamento do marker exigido, não demonstração de que o servidor omite ownership. Isso é lacuna de prova, não achado técnico. Ainda falta validar no runtime real: canário com marker de ownership de B, leitura de A contendo o mesmo marker, B-own/A-own e anon control; live acceptance e wiring. Nenhum tráfego novo foi enviado nesta etapa. Sem claim de correção verificada ou finding confirmado.
