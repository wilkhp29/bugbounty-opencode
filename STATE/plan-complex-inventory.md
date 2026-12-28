# Inventário do Plano Complexas — FASE 0

Data: 2026-12-28. Escopo de trabalho lido em `STATE/SCOPE.md`: BB, `ESTRITA`, somente `http://localhost:3000`; criação/mutação apenas em fixtures test-owned quando expressamente autorizada. Não foi enviado tráfego nesta fase. PATH CHECK: PASS, registrado em `STATE/path-check.md`.

## Artefatos lidos

`README.md`; `docs/designs/dany-rust/design_draft.md`; `docs/designs/dany-rust/concepts_brief.md`; `docs/designs/dany-rust/goldfish_review_report.md`; `STATE/class-registry.json`; `STATE/SCOPE.md`; `STATE/run23-report.md`; `STATE/run24-report.md` (checkpoint mais recente).

## Estado reportado das fatias anteriores

| Fatia/base | Estado | Evidência localizada / limite |
|---|---|---|
| 7 — LLM/G1/G2 | Parcial/degradado | `scripts/bb_adversarial_intent.py:11,111-122`, `scripts/test_adversarial_intent.py`; provider falhou 0/10 schema válido (`STATE/provider-run13.md`, `STATE/provider-run13.json`). Não usar LLM para hipótese complexa sem novo gate. |
| 8 — benchmark | Parcial | Lab sintético e baseline documentados em `docs/ofensivo/README.md:147-153`, `docs/ofensivo/benchmark-baseline.json`; não é o benchmark expandido T3/WAF/limpo requerido. Run24 registra 12/118, sem delta. |
| 9 — browser | Implementado como helper local, não como prova de cobertura atual | `scripts/bb_browser.py` e `scripts/test_run12_browser.py`; Run19 reporta Chromium headless e 12/12 testes, mas XSS real ficou unresolved (`STATE/run19-report.md`). Gate de browser externo e bypass wiring não comprovados nesta fase. |
| 10 — loop/chain/oracles | Parcial | `scripts/bb_loop.py:256-270,647-654,773-774`; Rust declara e persiste chains em `dany/src/main.rs:587-597,1239-1250`; design/declaração não demonstra cadeia runtime 3+ níveis retomável. |
| 11 — oracles / browser / RAG | Parcial | `scripts/bb_oracle_library.py:11-14,88+`; testes de race/oracles em `scripts/test_run11_oracles.py:388-434`; helpers RAG em `scripts/bb_rag_bridge.py`. Cobertura unitária não é finding live. |
| 12 — harness/benchmark | Parcial | `scripts/run12_drivers.py`, `scripts/run12_browser.py` e `STATE/run12-report.md`; benchmark e browser têm evidência anterior, mas T3 requerido não está todo semeado nem confirmado. |
| 13 — health/provider | Falhou gate | 0/10 JSON schema-válido, modelo não identificado; `STATE/provider-run13.md` e `STATE/run13-report.md`. Não repetir provider call sem a fase de gate formal e configuração nova. |

## Capacidades pedidas no inventário 7–13

| Capacidade | Estado | Localização / evidência |
|---|---|---|
| Browser Chromium/CDP | Parcial | Selenium headless `scripts/bb_browser.py`; testes `scripts/test_run12_browser.py`; Run19 stored-XSS sem execução observada. Não há evidência de `headless_chrome` Rust. |
| Chain | Parcial | Rust chain ledger `dany/src/main.rs:587-597`; Python `scripts/bb_loop.py:256-270`; não prova execução e retomada de cadeia 3+ níveis. |
| RAG ingest | Parcial | `scripts/bb_rag_bridge.py`, `rag/src/main.rs:416` (ingest exige finding independently verified); não há finding novo confirmado na Run24 nem aprendizagem de achado neste ciclo. |
| gfuzz | Ausente/não localizado | Busca no inventário por `gfuzz` não achou engine dedicada; a busca textual ampla não prova ausência absoluta. |
| `dany hunt` end-to-end/resume 4h | Ausente/não comprovado | README descreve CLI/runtime local, sem aceite `hunt` 4h; runtime Rust é descrito como sem adapter ativo em `goldfish_review_report.md:33-35`. |
| Benchmark expandido | Parcial | Baseline sintético existe; sem F1/T3/WAF e comparação por classe requerida. |
| WebSocket | Não comprovado | Não localizado teste E2E compatível entre os arquivos inspecionados; requer inventário focalizado antes de declarar ausente no repositório inteiro. |
| GraphQL | Parcial/não comprovado | Sinais e classes aparecem em `dany/src/recon.rs:70-92`; nenhum E2E local validado identificado nesta fase. |
| Web3 | Parcial | `labs/web3/README.md:6-17`: laboratório/aula offline; explicitamente não conecta carteira/RPC nem cria transação local. Aceite da transação/finding não satisfeito. |
| Race real | Parcial | `offensive/race.py` documentado em `docs/ofensivo/README.md:21`; suporte de oráculo/testes existe, mas não harness Rust novo nem finding T3 live semeado comprovado. |
| Domain library/G1/G2 | Parcial | `scripts/bb_domains.py`, `scripts/bb_adversarial_intent.py`, testes dedicados; integração e critérios da fatia 16 precisam de validação. |

## Estado de prova e próximo trabalho

O checkpoint mais recente é `STATE/run24-report.md`: 0 findings novos confirmados; 7 unresolved, 2 tested-negative históricos e 8 not implemented no registry; o próximo trabalho indicado é reparar captura/validação sanitizada de ownership BOLA em fixtures novas e então implementar tri-response de sensitive data com testes, live acceptance e wiring. Esse item é prioritário antes de ampliar execução.

Este inventário é estático e provisório; não declara cobertura completa nem valida findings. Nenhuma rede, browser ou provider foi chamado nesta FASE 0. Próximo passo DECLARADO: consolidar a leitura das fatias 7–13/últimos checkpoints e fechar o gap BOLA/oracle conforme Run24 antes das fatias 15–18; depois executar gates offline e apenas então qualquer teste autorizado no localhost, um por vez, com ledger/evidence.
