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
