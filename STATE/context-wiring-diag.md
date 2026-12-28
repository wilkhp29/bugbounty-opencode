# Run 6 cont. 3 — diagnóstico de wiring de contexto

Data: 2026-12-28. Diagnóstico read-only; nenhum tráfego ao Juice Shop nesta fase.

## Métrica e local de cálculo

`62.951` é calculado por `scripts/opencode_integrity.py:86-108`, em `context_summary(conn, session, budget)`. A função soma, para cada mensagem `assistant` da sessão, `tokens.input + tokens.cache.read + tokens.cache.write`, define `latest` pelo último sample e `peak` pelo máximo. `scripts/dany_health.py:65-84` escolhe a sessão root Dany mais recentemente atualizada, chama `context_summary`, calcula percentual/excesso e conta registros `type='compaction'`. A medição é pós-fato de chamadas já armazenadas no SQLite; não é preflight do prompt atual antes de envio.

Medição repetida durante este checkpoint: `samples=20`, `latest=62951`, `peak=67583`, `budget=32000`, `over_budget=20`, `compactions=0`.

## Evidência de componente órfão

Busca no projeto por `bb_context`, `decision_cycle_context`, `compact_if_needed`, `check_context` e `enforce_context`:
- definições/helper: `scripts/bb_context.py:25-177`;
- chamadas em `bb_context.py`: `decision_cycle_context()` chama `rag_injection_cap`, `summarize_history`, `sanitize_prompt` e `compact_if_needed` (`:135-162`); CLI chama `decision_cycle_context()` em `:194`;
- testes chamam o helper em `scripts/test_context.py`;
- **não existe chamada em `scripts/bb_loop.py`, `dany/src/llm.rs`, `dany/src/main.rs` nem plugin Dany para esse helper**.
Conclusão: o helper é órfão do caminho ativo; seus testes não demonstram proteção do runtime.

## Configuração auto-compaction

`/home/wilkhp29/.config/opencode/opencode.json:160-166` contém `compaction.auto=true`, `keep.tokens=8000`, `buffer="10%"`. O consumidor é o runtime/servidor OpenCode, não `bb_context.py` nem `dany_health.py`. A função interna concreta que dispara auto-compaction não está no workspace deste projeto, portanto não é possível apontar uma função fonte local. A evidência operacional é a consulta do banco de sessão: 0 mensagens `compaction` na sessão medida. Logo, não afirmar que essa config dispara compactação nesse caso nem que respeita threshold customizado de 32.000.

## Diagrama do caminho e ponto exato disponível

```text
sessão interativa Dany
  -> serviço/runtime OpenCode (monta prompt + histórico + tools)
  -> compaction interna configurada em ~/.config/opencode/opencode.json
  -> provedor/modelo

loop externo scripts/bb_loop.py
  -> executor / gate de HTTP
  -> NÃO chama bb_context e NÃO chama Dany LlmClient

binário Rust deste repo (caminho separado)
  dany/src/main.rs:639 complete_json(...)
  -> dany/src/llm.rs:66-87 constrói request e envia em :77
  -> 9Router /chat/completions
```

Ponto de hook selecionado para o **binário Rust deste repo**: `dany/src/llm.rs`, imediatamente antes de serializar/enviar o request em `complete_json` (atualmente envio em `:77`). Motivo: esse ponto vê `system` e `user` completos e pode falhar fechado antes de 9Router. Isso NÃO protege, por si só, a sessão Dany interativa/serviço OpenCode. Para cobrir o consumidor que produziu 62.951, é necessário um hook suportado no runtime/servidor OpenCode antes do dispatch, ou um adaptador de sessão que intercepte a montagem/dispatch. Tal hook não está implementado nem provado aqui.

## Bypass test

**Não executado.** O teste exigido precisa desligar um hook já wired e observar uma chamada LLM falhar. Atualmente não há hook de contexto no caminho interativo para desligar; simular uma chamada pelo binário Rust não provaria wiring da sessão OpenCode que mediu 62.951. Executar bypass neste estado geraria uma falsa aceitação. Resultado: Gate 1 não passa.

## Estado de implementação

Nenhum hook, compactação, contador durável, bypass fail-closed ou teste de 3 ciclos foi implementado neste checkpoint. A cap RAG, sumarização N=8 e compactação em `bb_context.py` seguem como helper offline. Não afirmar contexto <=32k, compactações >=1 ou que G1 recebeu top-5 completo no caminho ativo.

## Causa raiz específica do bloqueio

**`bb_context.py` não está no caminho ativo:** o loop `scripts/bb_loop.py` não o chama e o runtime OpenCode externo ao projeto monta/envia o prompt sem passar por esse módulo. O único request path local Rust em `dany/src/llm.rs:66-87` é outro caminho e não é o que `dany_health.py` mede. Sem hook suportado no serviço OpenCode ou mudança do dispatcher que realmente atende a sessão, o bypass test não pode demonstrar falha fail-closed. Estado: `blocked-por-contexto-wiring`.
