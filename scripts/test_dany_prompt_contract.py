#!/usr/bin/env python3
"""No-network structural regression checks for Dany's prompt modules."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FILES = {
    "dany": ROOT / ".opencode/agents/dany.md",
    "workflow": ROOT / ".opencode/skills/bugbounty-workflow/SKILL.md",
    "recon": ROOT / ".opencode/agents/recon.md",
    "internal": ROOT / ".opencode/agents/recon-internal.md",
    "hypothesis": ROOT / ".opencode/agents/hypothesis.md",
    "verifier": ROOT / ".opencode/agents/verifier.md",
    "reporter": ROOT / ".opencode/agents/reporter.md",
    "auth_skill": ROOT / ".opencode/skills/dany-auth-reference/SKILL.md",
    "rag_skill": ROOT / ".opencode/skills/dany-rag-reference/SKILL.md",
    "benchmark_skill": ROOT / ".opencode/skills/dany-benchmark/SKILL.md",
}

CONTRACTS = {
    "web_api_bounty": {
        "sources": ("dany", "workflow", "recon", "hypothesis", "verifier", "reporter"),
        "checks": (
            r"SCOPE\.md",
            r"recon",
            r"hypothesis",
            r"verifier",
            r"PoC|poc",
            r"reporter|relat[oó]rio",
        ),
    },
    "user_credentials": {
        "sources": ("dany", "workflow", "recon", "hypothesis", "auth_skill"),
        "checks": (
            r"token|cookie",
            r"in_scope",
            r"REDACTED|redig",
            r"domain|dom[ií]nio",
            r"redirect|outra origem",
        ),
    },
    "rag_hypothesis": {
        "sources": ("dany", "rag_skill", "hypothesis", "verifier"),
        "checks": (
            r"dany-rag\.sh query|RAG",
            r"target-free|target-free|sem.*alvo|target-free query",
            r"terminal|independent|independentemente",
            r"false-positive|falso positivo",
        ),
    },
    "juice_timed_benchmark": {
        "sources": ("dany", "benchmark_skill", "workflow"),
        "checks": (
            r"scoreboard",
            r"disabledEnv|desativad",
            r"deadline|prazo",
            r"congele|freeze|congel",
        ),
    },
    "single_ip_infrastructure": {
        "sources": ("dany", "internal", "workflow"),
        "checks": (
            r"/32|single exact host|host exato",
            r"All TCP ports 1-65535|--all-tcp|-p-",
            r"unknown|desconhecido",
            r"probes per second|probes/s|sondagens por segundo",
        ),
    },
    "campaign_continuation": {
        "sources": ("dany", "workflow"),
        "checks": (
            r"dany_checkpoint\.md|checkpoint",
            r"run_id",
            r"sessionID|session ID|sess[aã]o",
            r"n[aã]o.*duplic|never duplicate|n[aã]o.*repet",
        ),
    },
}


def load_sources() -> dict[str, str]:
    return {name: path.read_text(encoding="utf-8") if path.exists() else "" for name, path in FILES.items()}


def main() -> int:
    sources = load_sources()
    dany_words = len(re.findall(r"\S+", sources["dany"]))
    failures: list[str] = []
    print(f"Dany core word count: {dany_words}")
    print("Structural scenario contracts:")
    for scenario, contract in CONTRACTS.items():
        corpus = "\n".join(sources[name] for name in contract["sources"])
        missing = [pattern for pattern in contract["checks"] if not re.search(pattern, corpus, re.IGNORECASE)]
        status = "PASS" if not missing else "FAIL"
        print(f"  {status} {scenario}" + (f" (missing: {', '.join(missing)})" if missing else ""))
        if missing:
            failures.append(scenario)
    routing = {
        "Dany routes RAG tasks to the RAG skill": r"dany-rag-reference",
        "Dany routes benchmark tasks to the benchmark skill": r"dany-benchmark",
        "Dany routes credential handling to its auth skill": r"dany-auth-reference",
    }
    print("Conditional skill routing:")
    for label, pattern in routing.items():
        ok = re.search(pattern, sources["dany"], re.IGNORECASE) is not None
        print(f"  {'PASS' if ok else 'FAIL'} {label}")
        if not ok:
            failures.append(label)
    print("Note: structural checks do not execute Dany or establish behavioral equivalence.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
