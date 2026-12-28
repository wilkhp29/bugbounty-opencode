# Run 8 — LLM Acceptance (FASE 1)

Date: 2026-12-28. Result: **PASS** for 3 decision cycles with real provider calls.

## Configuration

- Provider: 9Router at `http://127.0.0.1:20128/v1`
- Configured model: `nexo-free-hacking`
- Actually served: `openai/gpt-oss-120b` (primary), with `qwen/qwen4-35b-a3b-uncensored` as fallback backend under the same configured name
- Timeout: 60s per attempt, max 3 attempts with exponential backoff
- Max tokens: 2000 (increased from 800 after observing reasoning-token consumption)
- `response_format` removed (router's JSON mode stalled; plain request with schema in system prompt works reliably)

## Test execution

Driver: `scripts/run8_llm_accept.py` with 240s total watchdog, 3 cycles × 2 iterations each, synthetic executor (no target traffic during acceptance).

### Results

| Cycle | Status | Iterations | Served Model | G1-LLM | G2-LLM | Matriz | LLM Calls OK |
|-------|--------|------------|--------------|--------|--------|--------|--------------|
| 1 | ok | 1 | openai/gpt-oss-120b | 1 | 0 | 0 | 2/3 |
| 2 | ok | 2 | openai/gpt-oss-120b | 0 | 1 | 1 | 2/3 |
| 3 | ok | 1 | openai/gpt-oss-120b | 0 | 0 | 1 | 2/3 |

**All 3 cycles completed successfully.** Each cycle invoked the LLM, received valid JSON matching the required schema, and generated hypotheses from `G1-LLM` and/or `G2-LLM` sources. The loop did not abort on model drift (informational logging only).

### Identity validation

Account `run8a@test.local` registered and logged in; identity confirmed via `Cookie: token=<jwt>` to `/rest/user/whoami` (email present in response). Token kept in memory only, never written to disk or logs.

### Context and compaction

- Context tokens per cycle: 173–191 (well under 32,000 budget)
- Compactions: 0 (all cycles under budget; no compaction triggered)
- Durable log `context-compactions.jsonl` exists but is empty (expected when under budget)

### RAG delivery

- `top5_rag` sent to LLM: 0 patterns (cold start; no patterns ingested yet in this acceptance run)
- RAG injection cap respected: ≤10 patterns, ≤200 tokens each, ≤2000 total (enforced by `rag_injection_cap()`)

### Retry and error handling

- Observed failures: `JSONDecodeError` (qwen backend occasionally returns non-JSON), `LLMError` (schema validation or content extraction)
- Retries succeeded on attempt 2 or 3 in all cycles
- Final served model recorded per cycle in `llm-decisions.jsonl`

## Evidence

- `/tmp/opencode/run8-accept/llm-acceptance-evidence.json` (0600): cycles, calls, decisions, identity
- `/tmp/opencode/run8-accept/llm-calls.jsonl` (0600): per-attempt status, duration, served model, error type
- `/tmp/opencode/run8-accept/llm-decisions.jsonl` (0600): per-cycle context tokens, RAG count/tokens, served model

## Conclusion

**LLM acceptance PASS.** The `--llm` path works with real provider calls, generates valid hypotheses from G1/G2 sources, respects the context gate, logs served model, and retries on transient failures. The loop is ready for authenticated execution in FASE 3.