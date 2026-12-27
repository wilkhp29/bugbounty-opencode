"""Histórico local das revisões escolares. Guarda apenas indicadores por questão."""
import hashlib
import json
import sqlite3


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))


def checksum(*fields):
    return hashlib.sha256(encode(fields).encode()).hexdigest()


class History:
    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS school_review(
            run TEXT PRIMARY KEY, signature TEXT NOT NULL, data TEXT NOT NULL,
            digest TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def load(self, run, signature):
        row = self.db.execute("SELECT signature,data,digest FROM school_review WHERE run=?",
                              (run,)).fetchone()
        if row is None:
            return []
        saved, data, digest = row
        if digest != checksum(run, saved, data):
            raise ValueError("Histórico corrompido")
        if signature != saved:
            raise ValueError("Modelos ou exercícios alterados. Use outra rodada")
        return json.loads(data)

    def append(self, run, signature, previous, item):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.load(run, signature) != previous:
                raise ValueError("Outra sessão atualizou a rodada")
            data = encode(previous + [item])
            self.db.execute("INSERT OR REPLACE INTO school_review(run,signature,data,digest) VALUES(?,?,?,?)",
                            (run, signature, data, checksum(run, signature, data)))
        previous.append(item)

    def dashboard(self):
        for run, signature, updated in self.db.execute(
                "SELECT run,signature,updated FROM school_review ORDER BY updated DESC"):
            items = self.load(run, signature)
            spec = json.loads(signature)
            yield dict(rodada=run, atualizado_utc=updated, concluidas=len(items),
                       total=spec["total"], versao=spec["versao"],
                       modelos=summary(spec["modelos"], items))

    def prune(self, days):
        if days < 1:
            raise ValueError("Informe pelo menos um dia")
        with self.db:
            return self.db.execute("DELETE FROM school_review WHERE updated < datetime('now', ?)",
                                   (f"-{days} days",)).rowcount


def summary(models, items):
    result = []
    for i, model in enumerate(models):
        rows = [item["medidas"][i] for item in items]
        scores = [r["erro"] for r in rows if r["erro"] is not None]
        result.append(dict(modelo=model, papel=rows[0].get("papel") if rows else None,
                           validas=len(scores), falhas=len(rows)-len(scores),
                           acertos=sum(r["ok"] for r in rows),
                           brier=sum(scores)/len(scores) if scores else None,
                           tempo_ms=round(sum(r["ms"] for r in rows))))
    return result
