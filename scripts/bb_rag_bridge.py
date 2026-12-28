#!/usr/bin/env python3
"""bb_rag_bridge — local bridge over Dany RAG / Turso with sanitization and
local score memory (Run 2, FASE 0).

The prebuilt `dany-rag` Rust binary has gaps this bridge closes:

  GAP-RAG-1  `ingest` requires a full proof envelope. This bridge offers a
             direct `insert(entry_sanitized)` path for heuristic patterns.
  GAP-RAG-2  `learn` only increments. `update_score(pattern_id, delta)`
             supports negative deltas for retroactive feedback.
  GAP-RAG-3  no delete for dany_patterns. Local scores can zero-out a pattern.
  GAP-RAG-4  no namespace. Domain is kept in local metadata as retrieval prior.
  GAP-RAG-5  metadata not filterable by domain/complexity/result/source.
             Local rag-scores.json carries these as retrieval priors.

Layout under a STATE dir:
    STATE/rag-scores.json   local pattern scores + metadata (mode 0600)
    STATE/rag-local.jsonl   append-only local corpus fallback (mode 0600)

The bridge is stdlib-only and offline-testable. When the Rust binary is
available it can delegate query/insert to it (adapter hooks below); otherwise
it uses the local corpus.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- sanitize

_SECRET_PATTERNS = [
    # Specific token shapes first so generic header patterns don't consume them.
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]+=*"),
    re.compile(r"(?i)\b(authorization|cookie|set-cookie|x-auth-token|x-api-key)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|credential)\b\s*[:=]\s*\S+"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),  # email/PII
    re.compile(r"(?i)\bsk-[A-Za-z0-9]{20,}\b"),  # openai-style keys
]


def sanitize(text: str) -> str:
    """Strip secrets/tokens/cookies/PII/raw authenticated responses.

    Replaces matches with a typed placeholder so structure is preserved but
    sensitive values are gone. Deterministic: same input -> same output.
    """
    if not isinstance(text, str):
        raise TypeError("sanitize expects str")
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub(lambda m: f"[REDACTED:{pat.pattern[:20]}]", out)
    # Collapse runs of whitespace introduced by redaction.
    out = re.sub(r"\s+", " ", out).strip()
    return out


# ---------------------------------------------------------------- local store

@dataclass
class PatternEntry:
    id: str
    surface: str
    category: str
    technique: str
    maturity: str  # validated | heuristic | anti_pattern
    summary: str
    domain: str = "generic"
    complexity: str = "A"  # A | B
    result: str = "open"   # open | accepted | rejected | confirmed
    source: str = "agent"  # agent | human
    recency_ts: float = field(default_factory=time.time)
    human_review: str = "pending"  # pending | accepted | rejected
    score: float = 1.0
    synthetic: bool = False  # Run 4: synthetic findings excluded from real retrieval


class RagBridge:
    """Local-first RAG bridge with score memory and sanitization."""

    def __init__(self, state_dir: str | Path):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.scores_path = self.state_dir / "rag-scores.json"
        self.corpus_path = self.state_dir / "rag-local.jsonl"
        self._scores: dict[str, PatternEntry] = {}
        self._load()

    def _load(self) -> None:
        if self.scores_path.exists():
            try:
                data = json.loads(self.scores_path.read_text())
                for pid, row in data.get("patterns", {}).items():
                    self._scores[pid] = PatternEntry(**row)
            except (json.JSONDecodeError, TypeError):
                self._scores = {}

    def _persist(self) -> None:
        payload = {"patterns": {pid: e.__dict__ for pid, e in self._scores.items()}}
        tmp = self.scores_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2))
        os.replace(tmp, self.scores_path)
        os.chmod(self.scores_path, 0o600)

    # ---- public API ----

    def insert(self, entry: dict) -> dict:
        """Insert a sanitized pattern. Returns {id, sanitized_fields, stored}."""
        required = {"id", "surface", "category", "technique", "maturity", "summary"}
        missing = required - set(entry)
        if missing:
            raise ValueError(f"missing fields: {sorted(missing)}")
        # Sanitize free-text fields.
        clean = dict(entry)
        for key in ("summary", "technique"):
            if key in clean and isinstance(clean[key], str):
                clean[key] = sanitize(clean[key])
        pid = clean["id"]
        existing = self._scores.get(pid)
        recency = clean.get("recency_ts", time.time())
        self._scores[pid] = PatternEntry(
            id=pid,
            surface=clean["surface"],
            category=clean["category"],
            technique=clean["technique"],
            maturity=clean["maturity"],
            summary=clean["summary"],
            domain=clean.get("domain", "generic"),
            complexity=clean.get("complexity", "A"),
            result=clean.get("result", "open"),
            source=clean.get("source", "agent"),
            recency_ts=recency,
            human_review=clean.get("human_review", "pending"),
            score=clean.get("score", 1.0),
            synthetic=clean.get("synthetic", False),
        )
        # Append to local corpus (JSONL) for cross-target fallback.
        with self.corpus_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(self._scores[pid].__dict__) + "\n")
        os.chmod(self.corpus_path, 0o600)
        self._persist()
        return {"id": pid, "stored": True,
                "sanitized_fields": ["summary", "technique"],
                "corpus_path": str(self.corpus_path)}

    def query(self, context: str, filters: dict | None = None,
              top_k: int = 5) -> list[dict]:
        """Retrieve patterns. Local-first; Rust binary is an optional adapter.

        filters: {domain, category, surface, maturity}. Returns ranked by
        score * domain_match * recency decay.
        """
        filters = filters or {}
        context_clean = sanitize(context)
        results = []
        for pid, e in self._scores.items():
            # Run 4: exclude synthetic patterns from real retrieval by
            # default; include them only when filters ask for it.
            if e.synthetic and not filters.get("include_synthetic", False):
                continue
            if filters.get("domain") and e.domain != filters["domain"]:
                continue
            if filters.get("category") and e.category != filters["category"]:
                continue
            if filters.get("surface") and e.surface != filters["surface"]:
                continue
            if filters.get("maturity") and e.maturity != filters["maturity"]:
                continue
            # Rank: score * recency decay (half-life 30 days).
            age_days = max(0.0, (time.time() - e.recency_ts) / 86400)
            recency = 0.5 ** (age_days / 30)
            domain_bonus = 1.5 if filters.get("domain") and e.domain == filters["domain"] else 1.0
            rank = e.score * recency * domain_bonus
            results.append({
                "id": pid, "surface": e.surface, "category": e.category,
                "technique": e.technique, "maturity": e.maturity,
                "summary": e.summary, "domain": e.domain,
                "complexity": e.complexity, "result": e.result,
                "score": round(rank, 4), "human_review": e.human_review,
            })
        results.sort(key=lambda r: r["score"], reverse=True)
        return results[:top_k]

    def update_score(self, pattern_id: str, delta: float,
                     domain: str | None = None) -> dict:
        """Increment/decrement taxa_sucesso. Negative delta = retroactive feedback."""
        if pattern_id not in self._scores:
            raise KeyError(f"unknown pattern: {pattern_id}")
        e = self._scores[pattern_id]
        e.score = max(0.0, e.score + delta)
        if domain:
            e.domain = domain
        e.recency_ts = time.time()
        self._persist()
        return {"id": pattern_id, "score": e.score, "domain": e.domain,
                "delta": delta, "persisted": True}

    def mark_review(self, pattern_id: str, decision: str) -> dict:
        """Record human review outcome (accepted/rejected)."""
        if pattern_id not in self._scores:
            raise KeyError(f"unknown pattern: {pattern_id}")
        if decision not in ("accepted", "rejected", "pending"):
            raise ValueError(f"invalid decision: {decision}")
        e = self._scores[pattern_id]
        e.human_review = decision
        if decision == "rejected":
            e.result = "rejected"
            e.score = max(0.0, e.score - 1.0)  # retroactive feedback
        elif decision == "accepted":
            e.result = "accepted"
            e.score = e.score + 1.0
        e.source = "human"
        e.recency_ts = time.time()
        self._persist()
        return {"id": pattern_id, "human_review": decision,
                "score": e.score, "persisted": True}

    def stats(self) -> dict:
        return {
            "total_patterns": len(self._scores),
            "by_maturity": {},
            "by_domain": {},
            "scores_path": str(self.scores_path),
            "corpus_path": str(self.corpus_path),
        }


# ---------------------------------------------------------------- CLI

def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Dany RAG bridge (local-first)")
    ap.add_argument("--state-dir", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("insert", help="insert a sanitized pattern JSON")
    i.add_argument("--file", required=True)

    q = sub.add_parser("query", help="query patterns")
    q.add_argument("--context", required=True)
    q.add_argument("--domain")
    q.add_argument("--category")
    q.add_argument("--top-k", type=int, default=5)

    u = sub.add_parser("update-score", help="increment/decrement score")
    u.add_argument("--pattern-id", required=True)
    u.add_argument("--delta", type=float, required=True)
    u.add_argument("--domain")

    m = sub.add_parser("mark-review", help="record human review")
    m.add_argument("--pattern-id", required=True)
    m.add_argument("--decision", required=True,
                   choices=["accepted", "rejected", "pending"])

    s = sub.add_parser("stats", help="show stats")

    args = ap.parse_args()
    bridge = RagBridge(args.state_dir)

    if args.cmd == "insert":
        entry = json.loads(Path(args.file).read_text())
        print(json.dumps(bridge.insert(entry), indent=2))
    elif args.cmd == "query":
        filters = {}
        if args.domain:
            filters["domain"] = args.domain
        if args.category:
            filters["category"] = args.category
        print(json.dumps(bridge.query(args.context, filters, args.top_k), indent=2))
    elif args.cmd == "update-score":
        print(json.dumps(bridge.update_score(args.pattern_id, args.delta, args.domain), indent=2))
    elif args.cmd == "mark-review":
        print(json.dumps(bridge.mark_review(args.pattern_id, args.decision), indent=2))
    elif args.cmd == "stats":
        print(json.dumps(bridge.stats(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
