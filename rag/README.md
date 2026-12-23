# Dany RAG (Rust + Turso Cloud)

Rust stores sanitized memory documents and their vectors in Turso Cloud. Ollama stays on loopback and generates embeddings locally. Memory text and embedding vectors are sent to the Turso database, so ingest only verifier-reviewed, sanitized cases.

## Configure Turso Cloud

1. Create a Turso database with vector support, for example with `turso db create dany-memory --tursodb`.
2. Get its URL with `turso db show --url dany-memory` and create a database token with `turso db tokens create dany-memory`.
3. Fill in `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` in `rag/.env`. For a fresh checkout, copy `rag/.env.example` to `rag/.env`. The launcher loads this file automatically; direct binary execution from the repository root also checks it.

`rag/.env` is ignored by Git. Do not commit or share the token. Ollama must be running locally with the model in `DANY_OLLAMA_MODEL` (default `bge-m3`).

## Use

```sh
./scripts/build-dany-rag.sh
./scripts/dany-rag.sh health
./scripts/dany-rag.sh status
./scripts/dany-rag.sh query --surface web_api --category authorization --text 'object ownership differs from role authorization; compare owner and denied controls' --n 5
./scripts/dany-rag.sh ingest /absolute/path/to/generic-pattern.json
./scripts/dany-rag.sh legacy-audit
```

Build once during setup, before an assessment. The campaign launcher never starts a Cargo compilation: if the release binary is missing, it fails immediately with the build command instead of spending the campaign timeout compiling dependencies.

The first command creates the target-free `dany_patterns` table in Turso. `status` reports only row counts by maturity. Retrieval can be filtered by surface and category and suppresses results beyond the cosine-distance threshold (default `0.40`); a returned match is still a hint, never proof. No target, program, product, domain, endpoint, asset ID, finding ID, or source reference is part of the schema.

## Ingest rules

Input JSON fields: `id` (`PATTERN-*`), `surface`, `category`, `technique`, `maturity` (`validated`, `heuristic`, or `anti_pattern`), `summary`, `recognition_signals`, `verification_steps`, `false_positive_controls`, and `safe_test_guidance`.

Store reusable vulnerability patterns only. Generalize evidence into recognition signals and verification guidance. Never include target/program names, products or versions, domains, IPs, URLs, endpoint paths tied to an engagement, asset/finding IDs, source references, raw requests/responses, credentials, cookies, tokens, PII, or secrets. The Rust validator rejects URL/domain/IP/email patterns, target-ledger IDs, secrets, and unknown fields. Retrieved patterns are hints, never proof; re-check scope and independently verify every hypothesis.

## Existing target-linked memory

Older versions used `dany_memory`, which stores per-program and per-product metadata. `legacy-audit` reports only its row count. After reviewing the count, an explicit `purge-legacy --confirm` permanently drops that old table. New queries never read the legacy table. Do not run the purge command without user authorization.

## CI

GitHub Actions always compiles the Rust CLI and runs local unit checks. To enable a Turso connectivity smoke check, set repository variable `TURSO_SMOKE_TEST=true` and secrets `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`. CI does not insert test memories into the persistent cloud database.

## Existing Chroma data

The former local Chroma volume is left untouched. This code change does not copy its records to Turso automatically; configure the Turso credentials first, then migrate only sanitized records that you want to keep. Do not delete the old Chroma volume until the migration is complete.

### Revisão adaptativa de conceitos

Na raiz do projeto, use `scripts/dany-rag.sh study quiz` para uma questão
sintética e responda A ou B. Use `scripts/dany-rag.sh study progress` para
ver o aproveitamento e a próxima revisão. Ambos inicializam a tabela se necessário.

A correção é local. A tabela Turso dany_study_scores_v1 guarda somente
pattern (acesso, logs, senhas, sql ou sessao), hits e misses. O histórico
é agregado para todos que usam esse banco, sem identificação individual.
Respostas inválidas não contam. O quiz não lê campanhas, não chama o LLM
e não grava perguntas, respostas, sites, escopo, horários ou vetores.
Os cartões e explicações vêm do catálogo local. O agendamento cobre os
cinco temas e depois pondera o número de tentativas pela frequência de erros.
O comando grade e a busca semântica recall mantêm seu histórico separado.

### Estudo adaptativo de SQL

Na raiz do projeto, use `scripts/dany-rag.sh study sql`. Responda A ou B
duas vezes. A primeira pergunta mede o conhecimento inicial. A segunda
verifica a aplicação do conceito após uma explicação. Se houver erro na
revisão, o programa mostra outra perspectiva. Uma entrada inválida cancela
a rodada sem atualizar os contadores.

Use `scripts/dany-rag.sh study sql --progress` para consultar os acertos
iniciais, acertos na revisão, transições de erro para acerto e o próximo tema.
O comando cria a tabela se necessário, sem registrar tentativas.

O catálogo local tem nove questões sobre valores, identificadores e evidência.
A ordem privilegia temas menos praticados e com mais erros. Cada tema usa
analogia, exemplo e contraste antes de favorecer os estilos com melhor taxa
suavizada de acertos na revisão. Periodicamente o estilo menos usado volta.
Uma melhora entre duas perguntas diferentes não comprova retenção ou
causalidade. O mecanismo adapta a seleção e não retreina o modelo.

A tabela Turso dany_sql_study_v1 guarda apenas códigos de tema e estilo e
contagens agregadas, compartilhadas por quem usa o mesmo banco. Não lê
campanhas, não envia as respostas ao LLM e não armazena texto livre.

### Biblioteca de fundamentos e auditoria

A partir da raiz, `scripts/dany-rag.sh study audit` conta cartões do modelo
de embedding ativo, correspondências exatas com o catálogo compilado, textos
duplicados, entradas não reconhecidas e tamanhos de vetor. A auditoria
abrange dany_study_v1, não mede as demais tabelas. Execute study save após
compilar o RAG para sincronizar cartões sem zerar as revisões.

- `python3 scripts/study_recall.py` mede a posição dos IDs esperados em
  36 perguntas de cobertura definidas antes da expansão.
- `python3 scripts/study_recall.py --scenarios` usa 12 paráfrases adicionais.
- Cada pergunta consulta o comando study recall com orçamento padrão de
  900 caracteres. Zero significa ausência no contexto entregue. A métrica
  top1 conta os primeiros lugares; top3 conta posições de um a três.
- Os conjuntos foram usados no desenvolvimento, inclusive para revisar duas
  explicações. Não são avaliações cegas de generalização ou da LLM.
- Só o módulo de estudos consulta esses cartões. O quiz e o benchmark
  study-pt-v2 têm bancos de perguntas próprios. A busca não é uma chamada
  automática do perfil do OpenCode.

- `python3 scripts/study_recall.py --final` usa 12 perguntas formuladas
  após os ajustes, sem nova calibração. São apenas duas por área.

Na avaliação com bge-m3, a cobertura em primeiro lugar passou de 5/36
com cinco cartões para 36/36 com 49. IDs ausentes contam como erro.
Nas paráfrases, o primeiro lugar passou de 9/12 para 11/12 após revisar
dois cartões, e os três primeiros de 10/12 para 12/12. No conjunto final,
ambas as métricas ficaram em 11/12. O cartão eng-regressao ficou fora
do contexto retornado. Esses resultados medem a recuperação por ID.
