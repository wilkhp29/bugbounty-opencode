# Dany prompt regression flow

This is a local, no-network contract benchmark for reorganizing Dany's prompt.
It checks whether the always-loaded dispatcher and the relevant on-demand
instructions still contain the rules needed for representative flows. It does
not claim to measure real-world vulnerability discovery or report acceptance.

## Scenarios

1. **Web/API bounty:** target and objective are supplied once; Dany creates an
   isolated scope, delegates recon, then hypotheses, independent verification,
   PoC, and reporting. No repeated intake questions.
2. **User-provided credentials:** Dany uses a supplied token/cookie only on an
   explicitly in-scope origin, checks its domain, redacts it, avoids repeated
   validation, and continues public work if authentication is incomplete.
3. **Hypothesis with RAG:** Dany queries only generic, target-free patterns,
   uses them as leads, validates independently, and learns only terminal,
   reusable lessons.
4. **Juice Shop timed benchmark:** Dany uses the app scoreboard as the score,
   handles active/disabled catalog items honestly, freezes new probes at the
   deadline, and distinguishes post-deadline verification.
5. **Single-IP infrastructure recon:** Dany restricts discovery to the exact
   host, follows scope before `-p-`, uses the low-noise helper, and resolves
   unknown services on open ports before ending recon.
6. **Campaign continuation:** Dany resumes the recorded run/checkpoint, merges
   each subagent result once, does not duplicate active sessions, and reports
   pending work instead of claiming completion.

## Baseline snapshot

Before restructuring, `.opencode/agents/dany.md` contains 8,646 whitespace-
delimited words. The prompt also repeats credential and RAG guidance found in
the workflow/specialist instructions, and includes benchmark-only procedures
in the dispatcher. The static contract checker records its exact word count
each time it runs.

## Limits of this benchmark

The checker is a structural regression guard: it verifies that required
instructions remain available in the core or the module selected for that
scenario. It does not execute the LLM or prove identical behavior. After any
prompt changes, compare a short dry-run for each scenario before treating
quality as unchanged.
