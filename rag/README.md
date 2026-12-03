# Dany RAG (Rust + ChromaDB)

Local retrieval memory for verifier-reviewed bug bounty, pentest, and CTF cases. Rust talks to the Chroma v2 HTTP API and to a local Ollama embedding endpoint. Neither service needs an API key; text and embeddings stay on this machine by default.

## Start services

```sh
docker compose -f rag/compose.yaml up -d
# bge-m3 já instalado neste ambiente; caso esteja ausente:
ollama pull bge-m3
cargo build --release --manifest-path rag/Cargo.toml
```

Set the optional `DANY_*` variables from `.env.example` in the shell that runs the CLI. Chroma and Ollama URLs must resolve to localhost; remote services are rejected so campaign data stays local.

## Use

```sh
rag/target/release/dany-rag health
rag/target/release/dany-rag query --program testfire --text 'regular user can access an admin endpoint' --n 5
rag/target/release/dany-rag ingest /absolute/path/to/sanitized-memory.json
```

Ingest JSON schema:

```json
{
  "id": "FIND-example",
  "program": "testfire",
  "product": "AltoroJ",
  "product_version": "unknown",
  "surface": "web",
  "category": "authorization",
  "technique": "BFLA",
  "status": "confirmed",
  "summary": "A standard user could read an administrative page.",
  "lesson": "Check role enforcement on every administrative route using a least-privileged account.",
  "evidence_summary": "Independent positive and negative controls were reproduced twice; no credentials or session values retained.",
  "source_ref": "STATE/findings.jsonl#FIND-example"
}
```

Only `confirmed` or `rejected` outcomes are accepted; rejected cases are recorded as avoid-list lessons and returned alongside confirmed cases with their status metadata. Never include raw requests, cookies, passwords, tokens, PII, or unredacted response bodies. The validator rejects common secret patterns and external URLs in provenance fields. Use a sanitized summary, not copied ledger evidence.

By default, retrieval is strictly filtered to the requested `program`; confirmed and rejected cases are both returned with their status. Dany must treat each result as a lead, never proof, re-check scope and current evidence, and independently verify every vulnerability. Cross-program reuse requires manual, human-reviewed sanitization and a deliberately curated shared collection; this MVP does not mix programs automatically.

## Data and privacy

Chroma persists records under its named Docker volume. `docker compose -f rag/compose.yaml down -v` permanently deletes that local vector memory. The Rust source stores no service credentials. Network listeners are bound to loopback.
