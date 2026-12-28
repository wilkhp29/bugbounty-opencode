# Run 7 — relatório de execução

Data: 2026-12-28. Fases 0 e 1 parcial; **Fase 2 não iniciada** por Gate 1 LLM acceptance incompleto. Não houve benchmark LLM nem novos desafios resolvidos.

## Fixes

- Health filter: `scripts/dany_health.py` agora filtra sessão root Dany pelo diretório exato. Projeto atual: 18 samples, latest/peak 68,181, 213.07% de 32k, 18/18 acima, zero compactions. Chat do workspace irmão: 27 samples, latest 67,628 (registro anterior). Não misturar os números. Ver `STATE/health-filter-fix.md`.
- Canário: Address test-only novo id 7 criado por account A; A lê HTTP 200; B não recebe corpo (HTTP 400). Gate 2 PASS no critério de não divulgação, status literal anotado. Ver `STATE/auth-setup.md`.

## LLM e contexto no loop

- LLM opt-in integrado em `scripts/bb_loop.py --llm`, via `scripts/bb_llm.py`, antes da escolha/classificação da ação; RAG top-5 passa por `rag_injection_cap`, schema valida G1/G2/G4 trace, retry ×3/backoff e estabilidade do model servido são implementados.
- Context gate em `bb_context.enforce_llm_context()` imediatamente antes da chamada. Bypass `--disable-bb-context` abortou a operação antes do provider e deixou `requests_used=0`; esse bypass passou.
- Cinco testes focados e 306 testes totais passaram.
- Contudo, não houve 3 ciclos habilitados com provider nem prova de modelo servido. Não há evidência de contexto ≤32k em chamadas reais, compactação durável em ciclos reais ou top-5 RAG completo anexado como aceito pelo provider. A montagem por ciclo pode não ultrapassar budget e gerar zero compactações.
- Gate de aceite LLM **FAIL / BLOCKED** (`STATE/llm-loop-acceptance.md`). A opção LLM existe, mas não está aceita para benchmark. O modelo servido é desconhecido.

## Benchmark / yield

- Run 5 rule baseline: 8/118 → 8/118, 0 desafios novos.
- Run 7: não executado. Resultado permanece 8/118 baseline; X novo não medido.
- Novelty LLM, yield G1/G2 LLM, findings reais não-B e 2ª iteração: não medidos. Não estimar nem mascarar.

## Limitações honestas

- Classe nova em BB: 0% budget para Complex-B, conforme política herdada.
- Combinação inédita por alvo: não medida.
- Business logic: percentual não medido.
- RAG está cold-start/sem prova de top-5 completo no provider.
- Contexto do chat OpenCode: separado do loop, ainda acima de 32k no projeto (68,181/32k); use sessão nova por run até o runtime ter janela/limite efetivo comprovado.
- Não promover respostas de modelo ou hipóteses para findings sem oracle, controle, identidade, impacto e reprodução.

## Próximo passo declarado

Não executar benchmark até completar aceite em modo LLM habilitado: 3 ciclos com contexto contabilizado ≤32k, pelo menos uma compactação durável, top-5 RAG completo e tokens anexados, teste de retry, schema inválido rejeitado e bypass bloqueando o dispatch. Após isso, executar benchmark separado e comparar com baseline 8/118. Nenhuma Fase 2 foi iniciada neste checkpoint.
