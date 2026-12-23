"""Caderno local de estudos e documentação. Recebe texto pela entrada padrão."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

LIMIT = 65536
TEMPLATE = """# Registro de correção

## Problema observado

## Impacto

## Referência à evidência sanitizada

## Correção recomendada

## Verificação da correção

## Responsável e data de revisão
"""


def digest(title, revision, body):
    data = json.dumps([title, revision, body], ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def setup(db):
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1):
        raise ValueError("Versão de banco incompatível")
    if version == 0:
        db.execute("""CREATE TABLE notes(
            title TEXT NOT NULL, revision INTEGER NOT NULL,
            body TEXT NOT NULL, checksum TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(title, revision))""")
        db.execute("PRAGMA user_version=1")


def checked(row):
    if row is None:
        raise ValueError("Documento ou versão inexistente")
    title, rev, body, checksum = row
    if digest(title, rev, body) != checksum:
        raise ValueError("Integridade inválida na versão " + str(rev))
    return body


def run(db, args):
    setup(db)
    if args.action in ("verificar", "backup"):
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Falha na integridade do SQLite")
        count = 0
        for row in db.execute("SELECT title,revision,body,checksum FROM notes"):
            checked(row)
            count += 1
        return f"{count} versões verificadas"
    if args.action == "listar":
        rows = db.execute("SELECT title,max(revision) FROM notes GROUP BY title ORDER BY title")
        return json.dumps(dict(rows), ensure_ascii=False, indent=2)
    title = args.title.strip()
    if not title or len(title) > 120 or not title.isprintable():
        raise ValueError("Título inválido")
    if args.action == "historico":
        rows = list(db.execute("SELECT revision,created FROM notes WHERE title=? ORDER BY revision DESC", (title,)))
        if not rows:
            raise ValueError("Documento inexistente")
        return json.dumps(rows, indent=2)
    query = "SELECT title,revision,body,checksum FROM notes WHERE title=?"
    latest = db.execute(query + " ORDER BY revision DESC LIMIT 1", (title,)).fetchone()
    if args.action in ("ler", "restaurar"):
        row = latest if args.version is None else db.execute(
            query + " AND revision=?", (title, args.version)).fetchone()
        body = checked(row)
        if args.action == "ler":
            return body
    else:
        body = args.body
    current = latest[1] if latest else 0
    if args.base is not None and args.base != current:
        raise ValueError(f"Conflito de edição. Versão atual {current}")
    if latest and checked(latest) == body:
        return f"Sem alterações. Versão {current}"
    rev = current + 1
    db.execute("INSERT INTO notes(title,revision,body,checksum) VALUES(?,?,?,?)",
               (title, rev, body, digest(title, rev, body)))
    return f"Versão {rev} salva"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("listar", "verificar", "modelo"):
        commands.add_parser(action)
    commands.add_parser("backup").add_argument("destino", type=Path)
    for action in ("salvar", "ler", "restaurar", "historico"):
        command = commands.add_parser(action)
        command.add_argument("title", metavar="TÍTULO")
        if action in ("ler", "restaurar"):
            command.add_argument("--version", type=int, required=action == "restaurar")
        if action in ("salvar", "restaurar"):
            command.add_argument("--base", type=int, help="Versão esperada, 0 para criar")
    args = parser.parse_args()
    if args.action == "modelo":
        print(TEMPLATE, end="")
        return
    os.umask(0o077)
    folder = Path.home() / ".local/share/dany/notes"
    try:
        if args.action == "salvar":
            raw = sys.stdin.buffer.read(LIMIT + 1)
            if len(raw) > LIMIT or not raw.strip():
                raise ValueError("Texto vazio ou maior que 64 KiB")
            args.body = raw.decode("utf-8")
        folder.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(folder / "notes.sqlite3")) as db, db:
            result = run(db, args)
            if args.action == "backup":
                snapshot = db.serialize()
                with args.destino.open("xb") as output:
                    output.write(snapshot)
                    output.flush()
                    os.fsync(output.fileno())
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Erro no caderno — {exc}\n")
    print(result, end="" if args.action == "ler" else "\n")


if __name__ == "__main__":
    main()
