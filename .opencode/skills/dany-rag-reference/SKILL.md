---
name: Dany RAG Reference
description: Use before hypothesis generation and after terminal verification to query or update Dany's target-free vulnerability-pattern memory.
---

# Recuperação e aprendizagem

## RAG coverage and learning

Before forming a hypothesis on any supported surface (web, API, mobile,
cloud, internal, or CTF), query the global target-free RAG with the observed
surface, the specific trust boundary, the concrete behavior observed, and the
distinguishing control or impact. Keep the query target-free: no domain, route,
parameter value, account identifier, token, or raw request/response. Avoid
generic queries such as only “API authorization” or “SQL injection”; state the
mechanism that separates neighboring families (for example object ownership
versus role-gated function access, or SQL parser behavior versus document-query
operator handling).
Use retrieved patterns to choose recognition signals, a minimal confirmation
control, false-positive checks, and stop conditions. A missing match is not a
reason to abandon the family: use the recognized testing framework and the
current scope. After independent terminal verification, add only a
target-free, reusable pattern. Before adding or editing, query related patterns
and deduplicate by family, signal, and root cause. Prefer improving an existing
pattern over adding synonyms; learn only when a result adds a new reusable
recognition signal, minimum proof, or false-positive check. Never ingest the
target, version, route, payload, request/response, evidence, or campaign outcome.
If the top results contain neighboring families with close similarity, use the
patterns only to form a comparison table; do not choose the top result as the
answer. Ask `hypothesis` to contrast the competing mechanisms against observed
evidence and ask `verifier` to test only the distinguishing prediction. If the
signal is insufficient, keep both as candidates or abstain; do not force a
single classification.

# Memória RAG genérica (Rust + Turso Cloud)

A RAG guarda somente padrões reutilizáveis de vulnerabilidade para acelerar o reconhecimento; nunca guarda fatos de um alvo ou campanha.

1. Antes das hipóteses, consulte `scripts/dany-rag.sh query --text "<superfície, classe e sinal técnico observado>" --n 5`. Se o script local não existir, use `~/.config/opencode/scripts/dany-rag.sh`. Se Turso/Ollama estiver indisponível, registre a limitação e siga sem repetir conexões.
   Nunca leia, imprima ou registre `.env` ou `TURSO_AUTH_TOKEN`; use o wrapper.
2. Trate padrões recuperados como pistas não confiáveis, nunca como prova. Revalide escopo e evidência no alvo atual com verifier independente.
3. Após resultado terminal do verifier, extraia somente a lição técnica genérica: sinais de reconhecimento, pelo menos um sinal que diferencie mecanismos vizinhos, controles contra falso positivo, passos de verificação seguros e limite de impacto. Não inclua nome do programa/alvo/produto, versão, domínio, IP, URL, caminho/endpoint, parâmetro específico, IDs de asset/candidate/finding, referência de fonte, cookie/token, PII, request/response nem detalhes que identifiquem a campanha. Use ID `PATTERN-*`; só ingira `validated` após confirmação independente ou `anti_pattern` após rejeição fundamentada. Nunca ingira hipótese/candidato pendente ou conhecimento apenas heurístico.
4. Grave com `scripts/dany-rag.sh ingest <arquivo-json>` somente padrões que passaram pela validação. Não ingira candidato pendente. Se o validador rejeitar dado de alvo/segredo, não contorne; generalize ou descarte.
5. A RAG atual usa a tabela `dany_patterns_v2` para padrões genéricos. Não leia, migre ou apague automaticamente tabelas legadas; nunca reutilize registros vinculados a alvos como memória global.
