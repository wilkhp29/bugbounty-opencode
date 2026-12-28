# Run 23 — relatório

## Estado, escopo e interface

Path check OK; PWD é PROJECT_ROOT e SHA-256 Run12 registrado em `STATE/path-check.md`. `SCOPE_DECISION: ESTRITA` foi gravado em `STATE/SCOPE.md` com origem operador/Run23; leitura passou a ser explícita. Contrato documentado em `STATE/autopilot-interface-run23.md`: `run(ctx)` retorna verdict, evidence path, requests_used, challenge_ids_moved e notes; driver importa função indicada, verifica contrato/schema de evidence e consome budget.

## Wrappers

Criados:
- `scripts/probes/bola_basket_item_probe.py:run`
- `scripts/probes/bola_basket_probe.py:run`
- auxiliar comum `scripts/probes/bola_probe_common.py`

Testes unitários: 8/8 verdes (`scripts/test_run23_wrappers.py`), incluindo cenários de orçamento, chamada de evidence, requests_used e mutações limitadas a POST de BasketItems novos. Live acceptance: uma execução por wrapper, cada uma criou A/B novas, fez leituras pareadas e gerou evidence válida; 17 e 20 requests. Ambos verdicts candidate, não findings. Artefatos correspondentes estão em `STATE/evidence/run23-bola*.json`.

## Registry e wiring

Registry alterado para 2 ready (`bola_basket_item`, `bola_basket`), 4 unresolved, 2 historical tested-negative/não-vulnerabilidade, 9 not_implemented, 0 scope mismatch. `STATE/class-registry.json` mode 0600.

Wiring test executado com 60s/80 requests: passou, 2 classes despachadas, 2 evidence válidas, 37 requests usados, stop reason `completed` (fila concluída, não budget esgotado), exit 0. Ver `STATE/autopilot-wiring-run23.md`. Prova de wiring é dispatch e consumo de contrato no autopilot; verdicts técnicos ficaram candidate.

## Execução real

Real autopilot com 600s/200 requests: complete, 2/2 classes, 37 requests totais dos wrappers, 163 restantes, 1.28s, stop `completed`. Basket item candidate (17 req; `STATE/evidence/run23-bola_basket_item-cf5142014f.json`); basket candidate (20 req; `STATE/evidence/run23-bola_basket-eb39de082c.json`). Nenhum challenge moved.

## Benchmark e findings

Scoreboard **12/118 → 12/118**, snapshots em `STATE/benchmark-run23-before.json` e `STATE/benchmark-run23-after.json`; nenhum desafio novo. Findings de segurança novos confirmados: 0; candidates: 2 probes BOLA, sem finding confirmado; tested-negative novo: 0; unresolved novo: 0. Classes não executadas: 9 `not_implemented` — login_sqli, admin_registration, reset_password_test_owned, csrf_browser, clickjacking, multiple_likes (#54), jwt_forge, api_only_xss (#2), reflected_xss_search (#66). Também ficaram fora sensitive_data, addresses, zero-star, registration, XSS e quantity.

## Limitações e nota ofensiva

Só contas e itens de carrinho novos; sem escrita em objeto preexistente, pagamento, reset, brute force ou tentativa de challenge adicional. Os dois wrappers foram testados contra o lab e evidence validou, mas seus oracles retornaram candidate; não elevar a finding. A cobertura é somente dessas duas classes; nenhum claim de assessment completo. Não houve browser, RAG ou provider. Quantidades de request incluem todos requests em `Session.request_rows`; scoreboard medido separadamente (2 leituras).

## Próximo passo declarado

Run24: mapear e encapsular `sensitive_data_api_users` somente com tri-resposta mínima e determinação de público-por-design; em seguida `admin_registration` com prova de role/capability read-only, sem UI/admin write; depois `login_sqli` com controles e budget baixo. Manter ESTRITA: não há evidência de que o teto de cobertura exija escopo mais amplo; afrouxar para LAB_CONTROLADO não é recomendado.
