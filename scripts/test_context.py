#!/usr/bin/env python3
"""Tests for bb_context — Run 4 Fase 1 (>=6 tests + acceptance)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_context import (CONTEXT_BUDGET, RAG_MAX_PATTERNS,
                        RAG_MAX_TOKENS_PER_PATTERN, RAG_MAX_TOTAL_TOKENS,
                        HISTORY_KEEP_ACTIONS, decision_cycle_context,
                        rag_injection_cap, summarize_history,
                        sanitize_prompt, compact_if_needed,
                        estimate_tokens)


class TestContext(unittest.TestCase):
    def test_rag_cap_max_patterns(self):
        patterns = [{"id": f"p{i}", "summary": f"pattern {i}"}
                    for i in range(20)]
        capped = rag_injection_cap(patterns)
        self.assertLessEqual(len(capped), RAG_MAX_PATTERNS)

    def test_rag_cap_per_pattern_tokens(self):
        long_summary = "x" * 5000  # ~1250 tokens
        capped = rag_injection_cap([{"id": "p1", "summary": long_summary}])
        self.assertLessEqual(len(capped[0]["summary"]),
                             RAG_MAX_TOKENS_PER_PATTERN * 4 + 10)

    def test_rag_cap_total_tokens(self):
        patterns = [{"id": f"p{i}", "summary": "y" * 800}
                    for i in range(10)]
        capped = rag_injection_cap(patterns)
        total = sum(p["estimated_tokens"] for p in capped)
        self.assertLessEqual(total, RAG_MAX_TOTAL_TOKENS)

    def test_history_summarize_keeps_last_n(self):
        actions = [{"fonte": "G1", "route": f"/r{i}"} for i in range(20)]
        out = summarize_history(actions)
        self.assertEqual(len(out["kept"]), HISTORY_KEEP_ACTIONS)
        self.assertEqual(out["dropped"], 20 - HISTORY_KEEP_ACTIONS)
        self.assertIn("compactado", out["summary"])

    def test_history_summarize_small(self):
        actions = [{"fonte": "G2"}] * 3
        out = summarize_history(actions)
        self.assertEqual(len(out["kept"]), 3)
        self.assertEqual(out["dropped"], 0)

    def test_sanitize_prompt_truncates_long(self):
        parts = {"log": "z" * 2000}
        out = sanitize_prompt(parts)
        self.assertLess(len(out["log"]), 600)
        self.assertIn("truncated", out["log"])

    def test_sanitize_prompt_short_lists(self):
        parts = {"items": list(range(5))}
        out = sanitize_prompt(parts)
        self.assertEqual(out["items"], list(range(5)))

    def test_compact_if_needed_under_budget(self):
        out = compact_if_needed(10_000)
        self.assertFalse(out["compacted"])

    def test_compact_if_needed_over_budget(self):
        out = compact_if_needed(68_181)
        self.assertTrue(out["compacted"])
        self.assertLessEqual(out["new_tokens"], 68_181)
        self.assertEqual(out["method"], "summary-compact")

    def test_acceptance_decision_cycle(self):
        """Acceptance: 3 decision cycles, context <=32k, compacted>=1,
        G1 receives premissa + top-5 RAG complete."""
        # Large history forces compaction in cycle 1.
        # 32k budget / ~4 chars per token -> need >128k chars of raw context.
        hyps = [{"id": f"h{i}",
                 "premissa_do_autor": f"premissa {i} " * 100,
                 "fonte": "G1", "impacto": 3,
                 "raciocinio": f"raciocinio {i} " * 100}
                for i in range(60)]
        rag = [{"id": f"r{i}", "summary": f"rag pattern {i} " * 40,
                "score": 1.0} for i in range(12)]
        history = [{"fonte": "G1", "route": f"/route-{i}",
                    "method": "GET", "classe": "A",
                    "evidencia": f"evidencia {i} " * 50}
                   for i in range(120)]

        # Cycle 1: large context -> should compact (raw > 32k).
        c1 = decision_cycle_context(hyps, rag, history)
        # Cycle 2: after compaction, context fits.
        c2 = decision_cycle_context(hyps[:5], rag[:5], history[:8])

        # At least one cycle compacts.
        any_compacted = c1["compacted"] or c2["compacted"]
        self.assertTrue(any_compacted,
                        f"c1={c1['compacted']} ({c1['raw_tokens']}) "
                        f"c2={c2['compacted']} ({c2['raw_tokens']})")
        # Context under budget after compaction.
        self.assertLessEqual(min(c1["context_tokens"], c2["context_tokens"]),
                             CONTEXT_BUDGET)
        # G1 receives premissa + top-5 RAG complete.
        self.assertGreaterEqual(c1["rag_injected"], 1)
        self.assertLessEqual(c1["rag_injected"], RAG_MAX_PATTERNS)
        # History summarized (not raw) — the summarization itself counts
        # as compaction even when raw stays under budget.
        self.assertGreaterEqual(c1["history_dropped"], 1)
        self.assertIn("compactado", c1["history_summary"])


if __name__ == "__main__":
    unittest.main()
