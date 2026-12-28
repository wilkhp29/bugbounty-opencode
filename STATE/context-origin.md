# Run 6 cont. 4 — origem das amostras de contexto

Data: 2026-12-28. Escopo limitado ao diagnóstico Gate 1; nenhuma Fase B–F.

## 1a — Origem das 27 amostras

A seleção de sessão está implementada em `scripts/dany_health.py:71-78`: seleciona a sessão root mais recentemente atualizada cujo `agent` é `Dany`, sem filtrar `directory`. Para essa sessão, `scripts/opencode_integrity.py:86-109` percorre mensagens `assistant` e calcula um sample por metadados de tokens. Consulta read-only ao banco OpenCode encontrou:

- agent `Dany`, model `{providerID: 9router, id: nexo-free-hacking, variant: high}`;
- 27 mensagens assistant, todas as 27 com metadados de tokens;
- 30 tool parts, além de 2 mensagens user;
- diretório armazenado: `/home/wilkhp29/workroot/bug-bounty` (workspace irmão, não `/home/wilkhp29/workroot/bugbounty-opencode`); título da sessão: `Bug bounty read-only no localhost:3000`.

**Veredito sobre as 27 amostras:** chamadas de modelo do chat/operador no runtime OpenCode, via modelo configurado no provider 9router. Não são amostras de `bb_loop.py`, do CLI Rust, nem de testes. Evidência de tipo de origem vem de `session_v2.agent/model/directory`, `session_message.type='assistant'` e respectivos metadados de tokens. As 27 mensagens individuais não foram vinculadas a cada dispatch individual porque o relatório de contexto não exporta IDs/horários de mensagem e não foi necessário ler transcrições.

**Gap de observabilidade e seleção:** o health script escolhe globalmente o root Dany mais recente sem filtrar projeto/diretório; portanto o rótulo “sessão ativa deste projeto” é impreciso. A origem é rastreável no nível da sessão, mas os samples não estão atribuídos a chamadas/tool-turns individuais e a sessão encontrada pertence ao workspace irmão. Corrigir monitor para emitir diretório e ID sanitizado/hash, e filtrar o diretório esperado, antes de usar esse agregado como acceptance do projeto. O valor 67k não prova o contexto de `bugbounty-opencode` nem de `bb_loop.py`.

## 1b — `bb_loop.py` usa LLM?

**Veredito: `bb_loop NÃO USA LLM`.**

- `scripts/bb_loop.py:37-46` importa `generate_matrix`, `classify`, `rank`, `g1_hypotheses`, `g2_prior_multiplier`, `make_hypothesis` e utilitários determinísticos; não importa `LlmClient`, SDK de provider ou cliente HTTP de chat.
- `scripts/bb_loop.py:266-280` inicia o loop e seleciona executor; `:328-344` monta G1 chamando função Python; `:345-...` monta G2; `:410-424` classifica/scoreia por funções locais; `:467-475` despacha a ação pelo executor/gate.
- O `urllib.request` no arquivo é usado pelo `RealExecutor` para HTTP ao alvo (`:117-...`, request em `:177-180`), não para 9Router/chat completions.
- G1 é regra/perguntas estáticas: `scripts/bb_adversarial_intent.py:106-134`, iterando `G1_QUESTIONS` e construindo strings/oracles. G2 é heurística: `scripts/bb_intent_extract.py:125-127` retorna multiplicador constante `1.5`. G3/domain e G4/traces também são lógica local; não há chamada LLM no loop.
- O Rust CLI é caminho separado: `dany/src/main.rs:639` chama `client.complete_json` em planejamento de hipóteses; `dany/src/llm.rs:66-89` faz request POST a `.../chat/completions` em `:77`. Isso não é `bb_loop.py`.

## 1c — mapa dos três caminhos

| Caminho | Usa LLM? | Passa por `bb_context`? | Alvo do fix |
|---|---|---|---|
| Chat/operador OpenCode (origem das 27 amostras) | Sim, provider/model 9router configurado em OpenCode | Não há evidência de chamada ao helper Python `bb_context`; OpenCode tem mecanismo nativo de compaction | Configuração de contexto/compaction do OpenCode e instrumentação que filtre sessão por diretório; não conectar este caminho ao helper externo sem hook suportado |
| `scripts/bb_loop.py` | **Não**; regras G1–G4 e executor de HTTP ao alvo | Não | Declarar rule-based por design, ou fazer trabalho de produto separado para LLM real e então integrar preflight `bb_context` antes de cada chamada LLM |
| CLI Dany/Rust | Sim em `PlanHypotheses`/`LlmCheck` | Não | Se esse runtime for alvo, integrar gate fail-closed dentro de `LlmClient::complete_json` antes de construir/enviar request; não é o loop Python nem a sessão que gerou os samples identificados |

## 1d — decisão pelo diagnóstico

Como `bb_loop.py` não chama LLM, não fazer wiring fictício de `bb_context` ali só para alterar o número 67k. A decisão atual é declarar o loop rule-based por design e tratar o 67k como agregado do chat OpenCode selecionado globalmente pelo health script. Se o requisito de produto for LLM no loop, isso é uma alteração arquitetural explícita (plugar LLM + contexto e teste de bypass); não foi implementada neste checkpoint.

## 1e — OpenCode config

Docs OpenCode V2 consultadas: `https://opencode.ai/docs/compaction/`. Config documenta `compaction.auto`, `compaction.keep.tokens`, `compaction.buffer`; limite de janela depende de `limit.input`/`limit.context` do modelo. `~/.config/opencode/opencode.json:160-166` tem `auto=true`, `keep.tokens=8000`, `buffer="10%"`. O objeto do modelo `9router/nexo-free-hacking` não declara `limit.input` nem `limit.context` em `~/.config/opencode/opencode.json:2-21`; não foi localizado override de limite para esse modelo. Logo, não há base para afirmar que OpenCode aplica limite rígido de 32k. A config contém API key; nenhum valor secreto deve ser copiado para STATE.

Não alterei config: a versão efetiva reportada anteriormente como OpenCode 2.4.4 não tem verificação de versão/build reproduzível neste checkpoint, e sem limite de modelo não se pode garantir ≤32k escolhendo `buffer` percentual. A config nativa compacta perto do limite conhecido do modelo; não impõe orçamento rígido de 32k. Operacionalmente, para manter um budget local ≤32k até definir limite efetivo, iniciar sessão nova a cada run e consultar o health com filtro de diretório; isso é mitigação, não aceite técnico.

## 1f — aceite

**Gate 1 permanece FAIL / não aceito.** Não foram feitos 3 ciclos no caminho corrigido, não há log durável de compactação comprovado para o diretório do projeto, não há prova de G1 receber premissa + top-5 RAG, e não houve bypass test de um hook ativo. Nenhum fix de runtime foi feito; não declarar 67k → ≤32k.
