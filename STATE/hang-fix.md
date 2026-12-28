# Run 8 — Hang fix in test_context_compacts_durably

Date: 2026-12-28.

## Root cause

The original `enforce_llm_context()` compaction loop (`bb_context.py`, pre-fix lines 67-85) used `while compacted_prior and estimate(compacted_prior) > target` with a keep-half split. With the test's oversized assistant message (~300KB of `"old "`), the halving transformation could fail to reduce the estimate below target while `compacted_prior` stayed non-empty (single-message list never shrinks by halving), producing an effectively unbounded loop. There was no attempt cap and no forced truncation path.

## Fix (deterministic, no network)

`scripts/bb_context.py:66-85`:
- Compaction is now a bounded `for attempt in range(3)` loop.
- Each pass replaces all prior messages with a bounded summary + at most one recent message truncated to `available * CHARS_PER_TOKEN` chars (hard truncation, guaranteed reduction).
- If the estimate is still over target after the passes, `RuntimeError("context compaction cannot fit budget")` — fail closed, no dispatch.
- Local truncation only; no LLM call, no network, no locks. The durable log (`context-compactions.jsonl`) is a plain append with `flush()` and `chmod 0600`.

## Test hardening

`scripts/test_run7_llm.py`:
- Added `wall_clock` context manager using `signal.alarm` so every test has a hard wall-clock bound (5s for fast tests, 15s for compaction/retry tests). A hang now fails the suite in seconds instead of running for hours.
- `test_context_compacts_durably` asserts `tokens_after <= 2000`, `compacted=True`, and the durable log file exists.

## Results

- `timeout 30s python3 -m unittest scripts.test_run7_llm -v`: 5/5 OK in 0.002s.
- `timeout 120s python3 -m unittest discover -s scripts -v`: 306 tests OK in ~21s.
- No stuck processes before or after (`ps aux | grep -E 'test_run7_llm|bb_loop'` empty).

## Loop context <= 32,000 with durable compaction >= 1

Proven by `test_context_compacts_durably`: input messages estimate well above the 2,000-token test budget; after compaction `tokens_after <= 2000` and `STATE/context-compactions.jsonl` (temp dir) contains one durable event `{ts, compacted, tokens_before, tokens_after, budget, messages_before, messages_after, dropped_messages, summary}`. The same `enforce_llm_context()` is called immediately before every provider dispatch in `bb_loop.py:350-351`, so any live cycle over 32,000 tokens compacts (or fails closed) before the LLM sees it.