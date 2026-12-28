# Run 4 — LLM Acceptance (Fase 2)

Data: 2026-12-27.

## 2a. Reprodução da inconsistência

5 chamadas não-streaming ao 9Router (nexo-free-hacking), latência e resultado:

| Call | Latência | JSON válido | SSE | Content |
|---|---|---|---|---|
| 0 | 4.78s | sim | não | `{"ready": true, "call": 0}` |
| 1 | 5.40s | sim | não | `{"ready": true, "call": 1}` |
| 2 | 11.71s | sim | não | `{"ready": true, "call": 2}` |
| 3 | 60.01s | **não** (timeout) | não | vazio |
| 4 | 18.11s | sim | não | `{"ready": true, "call": 4}` |

**Taxa de falha: 1/5 (20%)** — call 3 estourou timeout de 60s (modelo demorando para responder).

## 2b. Reprodução GAP-LLM-STREAM

**Confirmado:** o 9Router retorna SSE (`data: {...}` chunks) mesmo com `stream:false` em algumas rotas. Na segunda bateria (com `bb_llm_client`), **todas as 5 chamadas vieram como SSE** (`sse=True`), embora `stream:false` tenha sido enviado.

**Causa raiz:** o 9Router (gateway) ignora o campo `stream:false` e faz streaming por padrão em pelo menos alguns modelos roteados. O runtime Rust (`dany/src/llm.rs:82`) faz `response.json()` direto → falha com "expected value at line 1 column 1" quando recebe SSE.

**GAP-9ROUTER registrado:** o gateway não honra `stream:false`. Impacto: latência/custo (streaming mantém conexão aberta mais tempo), e clientes que esperam JSON único falham.

## 2c. Correções aplicadas

`scripts/bb_llm_client.py` implementa:
- **retry com backoff (máx 3):** tentativas 1s, 2s, 4s (exponencial, cap 8s) quando JSON inválido.
- **validação de schema obrigatória:** `default_schema` (JSON object com ≥1 chave) e `hypothesis_schema` (campos G1/G2) — rejeita resposta fora do schema, não "chuta" interpretação.
- **parser SSE:** acumula chunks `delta.content` até `[DONE]`; funciona com `stream:false` não respeitado.

## 2d. Teste de aceitação

5 chamadas consecutivas ao 9Router real com `bb_llm_client` (retry + schema + SSE parser):

| Call | ok | attempts | Latência | SSE | Content |
|---|---|---|---|---|---|
| 0 | sim | 1 | 5.49s | sim | `{"ready": true, "call": 0}` |
| 1 | sim | 1 | 25.5s | sim | `{"ready": true, "call": 1}` |
| 2 | sim | 1 | 1.7s | sim | `{"ready": true, "call": 2}` |
| 3 | sim | 1 | 16.09s | sim | `{"ready": true, "call": 3}` |
| 4 | sim | 1 | 9.88s | sim | `{"ready": true, "call": 4}` |

**Resultado: 5/5 válidas (≥4 exigido).** Todas as chamadas vieram como SSE (GAP-LLM-STREAM confirmado), mas o parser do cliente lidou com todas. Retry não foi necessário (todas passaram no primeiro attempt), mas está testado em `test_llm_client.py` (8 testes OK).

**Veredicto: LLM ≥4/5 válidas: SIM (5/5).** G1/G2 não ficam limitados por LLM.

## Testes

`test_llm_client.py`: 8 testes OK (valid JSON, retry, schema, SSE, max retries, default schema, hypothesis schema, aceitação 5 calls).
