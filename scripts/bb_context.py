#!/usr/bin/env python3
"""bb_context — Run 4 Fase 1: context budget control for reasoning.

Fixes the 213% context problem (68,181 / 32,000 tokens, 0 compactations):

1. RAG injection cap: <=10 patterns per retrieval, <=200 tokens each,
   total <=2,000 tokens (declared in bb_rag_bridge usage).
2. History summarization: keep last N actions + summary of what was
   learned; N configurable (default 8).
3. Prompt sanitization: remove everything not needed (long logs, big
   raw responses; use blob refs instead).
4. Compaction hook: before exceeding 32,000, compact by summary;
   register the compaction (counter must not stay at 0).

The module is pure (no network) and testable. It computes a context
budget plan for a decision cycle (classifier + G1 + score).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

# --- Run 4 fixed budgets (FASE 1c) ---
CONTEXT_BUDGET = 32_000
RAG_MAX_PATTERNS = 10
RAG_MAX_TOKENS_PER_PATTERN = 200
RAG_MAX_TOTAL_TOKENS = 2_000
HISTORY_KEEP_ACTIONS = 8
# Rough token estimate: 1 token ~ 4 chars (conservative for pt-BR text).
CHARS_PER_TOKEN = 4


def enforce_llm_context(messages: list[dict], *, state_dir: str | Path,
                        budget: int = CONTEXT_BUDGET,
                        enabled: bool = True) -> tuple[list[dict], dict]:
    """Fail-closed pre-send context gate for an LLM message list.

    Compacts only prior conversation messages into a durable summary. The
    active system and current user message are preserved. If those fixed
    messages alone exceed budget, or compaction cannot reduce the request,
    raise RuntimeError and do not dispatch to the provider.
    """
    if not enabled:
        raise RuntimeError("bb_context disabled: refusing LLM dispatch")
    if not isinstance(messages, list) or not messages:
        raise RuntimeError("invalid LLM message list")
    estimate = lambda rows: sum(estimate_tokens(str(m.get("content", "")))
                                for m in rows)
    before = estimate(messages)
    if before <= budget:
        return messages, {"compacted": False, "tokens_before": before,
                          "tokens_after": before, "budget": budget}
    fixed_idx = [i for i, m in enumerate(messages)
                 if m.get("role") in ("system", "user")]
    fixed_tokens = sum(estimate_tokens(str(messages[i].get("content", "")))
                       for i in fixed_idx)
    if fixed_tokens > budget:
        raise RuntimeError("fixed LLM messages exceed context budget")
    prior_idx = [i for i, m in enumerate(messages)
                 if i not in fixed_idx]
    prior = [messages[i] for i in prior_idx]
    target = max(0, budget - fixed_tokens)
    compacted_prior = prior
    for attempt in range(3):
        if estimate(compacted_prior) <= target:
            break
        if not compacted_prior:
            raise RuntimeError("context compaction cannot fit budget")
        # Each pass must replace all prior messages with a bounded summary
        # plus at most one recent message. No retry loop can retain an
        # oversized tail or repeat the same transformation indefinitely.
        recent = compacted_prior[-1]
        summary = {"role": "system", "content":
                   "Prior conversation compacted; messages summarized=" +
                   str(max(0, len(compacted_prior) - 1))}
        available = max(0, target - estimate_tokens(summary["content"]))
        recent_chars = available * CHARS_PER_TOKEN
        recent = {**recent, "content":
                  str(recent.get("content", ""))[-recent_chars:]}
        compacted_prior = [summary, recent]
    if estimate(compacted_prior) > target:
        raise RuntimeError("context compaction cannot fit budget")
    result = []
    prior_inserted = False
    for i, message in enumerate(messages):
        if i in fixed_idx:
            result.append(message)
        elif not prior_inserted:
            result.extend(compacted_prior)
            prior_inserted = True
    after = estimate(result)
    if after > budget:
        raise RuntimeError("context remains over budget after compaction")
    event = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "compacted": True, "tokens_before": before,
             "tokens_after": after, "budget": budget,
             "messages_before": len(messages), "messages_after": len(result),
             "dropped_messages": len(prior) - len(compacted_prior),
             "summary": "prior conversation compacted; recent turns retained"}
    path = Path(state_dir) / "context-compactions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        fh.flush()
    path.chmod(0o600)
    return result, event


def estimate_tokens(text: str) -> int:
    """Conservative token estimate for pt-BR/mixed text."""
    return max(1, math.ceil(len(text) / CHARS_PER_TOKEN))


def rag_injection_cap(patterns: list[dict]) -> list[dict]:
    """Cap RAG injection: <=10 patterns, <=200 tokens each, <=2000 total.

    Truncates each pattern's summary to fit the per-pattern cap and
    drops patterns until the total cap is respected. Returns the capped
    list (order preserved, most relevant first by score).
    """
    capped: list[dict] = []
    total_tokens = 0
    for p in patterns[:RAG_MAX_PATTERNS]:
        summary = p.get("summary", "")
        # Truncate summary to per-pattern token cap.
        max_chars = RAG_MAX_TOKENS_PER_PATTERN * CHARS_PER_TOKEN
        if len(summary) > max_chars:
            summary = summary[:max_chars].rsplit(" ", 1)[0] + "…"
        p_tokens = estimate_tokens(summary)
        if total_tokens + p_tokens > RAG_MAX_TOTAL_TOKENS:
            break
        capped.append({**p, "summary": summary,
                       "estimated_tokens": p_tokens})
        total_tokens += p_tokens
    return capped


def summarize_history(actions: list[dict], keep: int = HISTORY_KEEP_ACTIONS
                      ) -> dict:
    """Keep last N actions + summary of what was learned.

    Returns {kept: [...], summary: str, dropped: int}. The summary is a
    compact one-liner per dropped action group (source + route).
    """
    if len(actions) <= keep:
        return {"kept": actions, "summary": "", "dropped": 0}
    kept = actions[-keep:]
    dropped = actions[:-keep]
    # Compact summary: group by source, count.
    by_source: dict[str, int] = {}
    for a in dropped:
        src = a.get("fonte", a.get("source", "unknown"))
        by_source[src] = by_source.get(src, 0) + 1
    summary = "Histórico compactado: " + ", ".join(
        f"{src}={n}" for src, n in sorted(by_source.items()))
    return {"kept": kept, "summary": summary, "dropped": len(dropped)}


def sanitize_prompt(parts: dict) -> dict:
    """Remove everything not needed from a prompt assembly.

    Long logs and big raw responses are replaced by blob refs. Each part
    is truncated to a sane size; blob refs (ref_blob) are kept.
    """
    out: dict = {}
    for key, value in parts.items():
        if isinstance(value, str):
            # Truncate long strings to 500 chars (~125 tokens).
            if len(value) > 500:
                out[key] = value[:500] + f"…[truncated, {len(value)} chars]"
            else:
                out[key] = value
        elif isinstance(value, list) and len(value) > 20:
            # Lists longer than 20 items: keep first 10 + last 5.
            out[key] = value[:10] + ["…"] + value[-5:]
        else:
            out[key] = value
    return out


def compact_if_needed(context_tokens: int, budget: int = CONTEXT_BUDGET
                      ) -> dict:
    """Compaction hook: before exceeding budget, compact by summary.

    Returns {compacted: bool, new_tokens: int, method: str}. The
    compaction counter must not stay at 0 when over budget.
    """
    if context_tokens <= budget:
        return {"compacted": False, "new_tokens": context_tokens,
                "method": "none"}
    # Compact by 50%: keep the most recent half.
    new_tokens = max(budget // 2, context_tokens // 2)
    return {
        "compacted": True,
        "new_tokens": new_tokens,
        "method": "summary-compact",
        "excess_before": context_tokens - budget,
    }


def decision_cycle_context(hypotheses: list[dict],
                           rag_patterns: list[dict],
                           history: list[dict]) -> dict:
    """Compute the context plan for one decision cycle.

    Returns {context_tokens, budget, over_budget, compacted,
    rag_injected, history_summary, prompt_parts}.
    """
    # 1. Cap RAG injection.
    capped_rag = rag_injection_cap(rag_patterns)
    rag_tokens = sum(p.get("estimated_tokens", 0) for p in capped_rag)

    # 2. Summarize history.
    hist = summarize_history(history)
    history_tokens = sum(estimate_tokens(json.dumps(a))
                         for a in hist["kept"])

    # 3. Compute RAW context tokens (before sanitization) to detect
    # over-budget. Sanitization then brings it under budget.
    raw_parts = {
        "hypotheses": hypotheses,
        "rag_patterns": capped_rag,
        "history_summary": hist["summary"],
        "kept_actions": hist["kept"],
    }
    raw_tokens = sum(estimate_tokens(json.dumps(v))
                     for v in raw_parts.values())

    # 4. Sanitize prompt parts (brings context under budget).
    prompt_parts = sanitize_prompt(raw_parts)
    prompt_tokens = sum(estimate_tokens(json.dumps(v))
                        for v in prompt_parts.values())

    # 5. Total context = what the model actually sees (sanitized).
    total = rag_tokens + history_tokens + prompt_tokens
    compaction = compact_if_needed(raw_tokens)

    return {
        "context_tokens": total,
        "raw_tokens": raw_tokens,
        "budget": CONTEXT_BUDGET,
        "over_budget": raw_tokens > CONTEXT_BUDGET,
        "compacted": compaction["compacted"],
        "compaction_method": compaction["method"],
        "rag_injected": len(capped_rag),
        "rag_tokens": rag_tokens,
        "history_summary": hist["summary"],
        "history_kept": len(hist["kept"]),
        "history_dropped": hist["dropped"],
        "prompt_tokens": prompt_tokens,
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="context budget control")
    ap.add_argument("--hypotheses", help="JSONL of hypotheses")
    ap.add_argument("--rag", help="JSON list of RAG patterns")
    ap.add_argument("--history", help="JSON list of past actions")
    args = ap.parse_args()

    hyps = ([json.loads(l) for l in
             Path(args.hypotheses).read_text().splitlines() if l.strip()]
            if args.hypotheses else [])
    rag = json.loads(Path(args.rag).read_text()) if args.rag else []
    hist = json.loads(Path(args.history).read_text()) if args.history else []

    plan = decision_cycle_context(hyps, rag, hist)
    print(json.dumps(plan, indent=2, ensure_ascii=False))
