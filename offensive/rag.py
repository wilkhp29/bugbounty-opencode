"""RAG local de padrões de exploração (SQLite FTS5, sem vetores externos).

Os padrões são independentes de alvo (sem URLs, IPs, e-mails ou IDs de campanha).
Ruído de tokenização é aceitável: o resultado é pista, nunca prova.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

SEED_PATH = Path(__file__).parent / "data" / "patterns.json"
DEFAULT_DB = Path.home() / ".local" / "share" / "dany" / "offensive-rag.sqlite3"

REQUIRED = (
    "id", "klass", "surface", "technique", "summary", "recognition_signals",
    "verification_steps", "false_positive_controls", "safe_test_guidance", "maturity",
)
_TARGETFUL_RE = [
    re.compile(r"https?://", re.I),
    re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
    re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}"),
]

SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS patterns USING fts5(
  id UNINDEXED, klass UNINDEXED, surface UNINDEXED, technique,
  summary, signals, steps, controls, guidance, maturity UNINDEXED,
  tokenize='porter unicode61'
);
"""


def _validate(record: dict[str, Any]) -> dict[str, Any]:
    missing = [k for k in REQUIRED if k not in record]
    if missing:
        raise ValueError(f"padrão sem campos: {', '.join(missing)}")
    for field in ("summary", "safe_test_guidance", "technique"):
        if not isinstance(record[field], str) or not record[field].strip():
            raise ValueError(f"campo textual vazio: {field}")
    for field in ("recognition_signals", "verification_steps", "false_positive_controls"):
        if not isinstance(record[field], list) or not record[field]:
            raise ValueError(f"campo de lista vazio: {field}")
    flat = json.dumps(
        {k: record[k] for k in ("summary", "recognition_signals", "verification_steps", "safe_test_guidance")},
        ensure_ascii=False,
    )
    for rx in _TARGETFUL_RE:
        if rx.search(flat):
            raise ValueError(f"padrão não é livre de alvo (URL/IP/e-mail): {record['id']}")
    if not str(record["id"]).startswith("PATTERN-"):
        raise ValueError("id de padrão deve começar com PATTERN-")
    if record["maturity"] not in ("validated", "heuristic", "anti_pattern"):
        raise ValueError("maturity deve ser validated, heuristic ou anti_pattern")
    return record


def _row(record: dict[str, Any]) -> tuple:
    return (
        record["id"], record["klass"], record["surface"], record["technique"],
        record["summary"], " | ".join(record["recognition_signals"]),
        " | ".join(record["verification_steps"]), " | ".join(record["false_positive_controls"]),
        record["safe_test_guidance"], record["maturity"],
    )


class PatternKB:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM patterns").fetchone()[0])

    def ingest(self, records: list[dict[str, Any]]) -> int:
        added = 0
        for record in records:
            _validate(record)
            self.conn.execute("DELETE FROM patterns WHERE id=?", (record["id"],))
            self.conn.execute(
                "INSERT INTO patterns(id, klass, surface, technique, summary, signals, steps, controls, guidance, maturity)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                _row(record),
            )
            added += 1
        self.conn.commit()
        return added

    def ingest_file(self, path: str | Path) -> int:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        records = raw if isinstance(raw, list) else [raw]
        return self.ingest(records)

    def seed(self) -> int:
        return self.ingest_file(SEED_PATH)

    def query(self, text: str, k: int = 5, klass: str | None = None) -> list[dict[str, Any]]:
        tokens = [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) >= 2]
        if not tokens:
            return []
        match_expr = " OR ".join(f'"{t}"' for t in tokens)
        sql = (
            "SELECT id, klass, surface, technique, summary, signals, steps, controls, guidance, maturity,"
            " bm25(patterns) AS rank FROM patterns WHERE patterns MATCH ?"
        )
        args: list[Any] = [match_expr]
        if klass:
            sql += " AND klass = ?"
            args.append(klass)
        sql += " ORDER BY rank LIMIT ?"
        args.append(int(k))
        rows = self.conn.execute(sql, args).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item.pop("rank", None)
            item["score"] = round(-float(row["rank"]), 4)
            out.append(item)
        return out


def load_seed() -> list[dict[str, Any]]:
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


def guidance(klass: str, text: str = "", k: int = 2) -> list[dict[str, Any]]:
    """Atalho: consulta o KB embutido em memória para uma classe (sem persistência)."""
    kb = PatternKB(":memory:")
    try:
        kb.ingest(load_seed())
        return kb.query(text or klass, k=k, klass=klass)
    finally:
        kb.close()
