"""Caderno local de estudos e documentação. Recebe texto pela entrada padrão."""
import argparse
import difflib
from contextlib import closing
import hashlib
import json
import math
from http.client import HTTPConnection, HTTPException
import os
import re
from pathlib import Path
import sqlite3
import sys
import tempfile
import remediation_metrics as remediation
import remediation_catalog as catalog

LIMIT = 65536
TEMPLATE = """# Registro de correção

## Resumo executivo e identificador interno do ativo

## Problema observado

## Causa e grau de certeza

## Afirmações observadas, inferidas e desconhecidas

## Impacto

## Referência à evidência sanitizada

Indique a fonte e a versão de cada afirmação.

## Contradições e limitações

## Correção recomendada

Indique a referência técnica, sua versão e o critério de aceite.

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


def verify(db):
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        raise ValueError("Versão de banco incompatível")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Falha na integridade do SQLite")
    count = 0
    last, expected = None, 1
    for row in db.execute("SELECT title,revision,body,checksum FROM notes ORDER BY title,revision"):
        if row[0] != last:
            last, expected = row[0], 1
        if row[1] != expected:
            raise ValueError("Histórico com lacuna de versões")
        checked(row)
        expected += 1
        count += 1
    return f"{count} versões verificadas"


def check_copy(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Cópia ausente ou inválida")
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        return verify(db)


def publish_copy(snapshot, destination):
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "backup.sqlite3"
        with staged.open("xb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(snapshot)
            output.flush()
            os.fsync(output.fileno())
        check_copy(staged)
        os.link(staged, destination)
        directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def run(db, args):
    if args.action in ("verificar", "backup"):
        db.execute("BEGIN")
        return verify(db)
    setup(db)
    if args.action == "catalogo":
        return json.dumps(catalog.catalog(db, checked, args.cwe), ensure_ascii=False, indent=2)
    if args.action == "indicadores":
        rows = db.execute("""SELECT title,revision,body,checksum FROM notes
            JOIN (SELECT title,max(revision) AS revision FROM notes
                  WHERE title GLOB 'correcao/*' GROUP BY title)
            USING(title,revision)""")
        return json.dumps(remediation.summarize(checked(row) for row in rows), indent=2)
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
    if args.action in ("ler", "restaurar", "comparar"):
        row = latest if args.version is None else db.execute(
            query + " AND revision=?", (title, args.version)).fetchone()
        body = checked(row)
        if args.action == "comparar":
            current_body = checked(latest)
            if body == current_body:
                return "Conteúdo idêntico"
            return "\n".join(difflib.unified_diff(
                body.split("\n"), current_body.split("\n"),
                f"v{args.version}", f"v{latest[1]}", lineterm="", n=1))
        if args.action == "ler":
            return body
    else:
        body = args.body
    if title.startswith(catalog.PREFIX):
        proposed = catalog.parse(title, body)
        if latest and proposed["parecer"] != "pendente":
            previous = catalog.parse(title, checked(latest))
            if previous != proposed:
                reused = db.execute(
                    "SELECT title,revision,body,checksum FROM notes WHERE title=?", (title,))
                if any(catalog.parse(title, checked(old))["revisao"] == proposed["revisao"]
                       for old in reused):
                    raise ValueError("Revisão já usada. Salve como pendente ou informe uma nova revisão.")
    if title.startswith(remediation.PREFIX):
        if title == remediation.PREFIX:
            raise ValueError("Informe um identificador após correcao/")
        remediation.parse(body)
    current = latest[1] if latest else 0
    if args.base is not None and args.base != current:
        raise ValueError(f"Conflito de edição. Versão atual {current}")
    if latest and checked(latest) == body:
        return f"Sem alterações. Versão {current}"
    rev = current + 1
    db.execute("INSERT INTO notes(title,revision,body,checksum) VALUES(?,?,?,?)",
               (title, rev, body, digest(title, rev, body)))
    return f"Versão {rev} salva"


def embed(text):
    conn = HTTPConnection("127.0.0.1", 11434, timeout=30)
    try:
        payload = json.dumps(dict(model="bge-m3", input=text, truncate=False))
        conn.request("POST", "/api/embed", payload, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Embedding indisponível ou texto longo demais")
        vector = json.loads(response.read(262144))["embeddings"][0]
        norm = math.hypot(*vector)
        if not norm or not math.isfinite(norm):
            raise ValueError
        return [v / norm for v in vector]
    except (HTTPException, OSError, KeyError, IndexError, TypeError, ValueError, OverflowError):
        raise ValueError("Não foi possível gerar o vetor local. Confira o Ollama e o tamanho da nota.") from None
    finally:
        conn.close()


def search(db, query, vectorize=embed):
    if not query.strip() or len(query.encode()) > 2048:
        raise ValueError("Consulta vazia ou maior que 2 KiB")
    rows = db.execute("""SELECT title,revision,body,checksum FROM notes
        JOIN (SELECT title,max(revision) AS revision FROM notes GROUP BY title)
        USING(title,revision)""")
    target = vectorize(query)
    matches = []
    for row in rows:
        vector = vectorize(checked(row))
        score = math.fsum(x*y for x, y in zip(target, vector, strict=True))
        matches.append(dict(titulo=row[0], versao=row[1], similaridade=round(score, 5)))
    return sorted(matches, key=lambda match: -match["similaridade"])[:5]


def consulta(text):
    text = text.strip().rstrip("?!.,").strip()
    text = re.sub(r"^(?:dany[, ]+)?(?:por favor[, ]+)?(?:pode |quero )?", "", text, flags=re.I)
    text = re.sub(r",? por favor$", "", text, flags=re.I)
    show = r"(?:mostre|mostrar|mostra|exiba|ver|consulte|consultar)"
    queries = {
        "listar": rf"(?:{show}|liste|listar|lista|quais s[ãa]o|quais)(?: as)?(?: minhas)? (?:notas|anota[çc][õo]es)",
        "verificar": r"(?:verifique|verificar|confira|checar)(?: a integridade do| o)?(?: meu)? caderno",
        "indicadores": rf"{show}(?: os)? indicadores(?: de corre[çc][õo]es)?",
        "catalogo": rf"{show}(?: o)? cat[áa]logo(?: de corre[çc][õo]es)?(?: (?:da |por )?CWE[ -]?([1-9][0-9]*))?",
        "historico": rf"{show}(?: o)? hist[óo]rico da nota (.+)",
        "ler": rf"(?:{show}|ler|leia|abra)(?: a)? nota (.+)",
    }
    for action, pattern in queries.items():
        match = re.fullmatch(pattern, text, re.I)
        if not match:
            continue
        if action in ("historico", "ler"):
            return [action, "--", match[1].strip().strip('"“”')]
        if action == "catalogo" and match[1]:
            return [action, "--cwe", "CWE-" + match[1]]
        return [action]
    raise ValueError('Pedido não reconhecido. Tente "liste minhas notas" ou "mostre a nota Banco".')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("listar", "verificar", "modelo", "modelo-indicador", "indicadores"):
        commands.add_parser(action)
    commands.add_parser("backup").add_argument("destino", type=Path)
    commands.add_parser("catalogo").add_argument("--cwe")
    commands.add_parser("plano-correcao", help="Consulta CVEs já identificadas, uma por linha").add_argument(
        "--validade-dias", type=int)
    commands.add_parser("verificar-backup").add_argument("copia", type=Path)
    commands.add_parser("buscar-local", help="Envia consulta e versões atuais ao Ollama local")
    for action in ("salvar", "ler", "restaurar", "historico", "comparar"):
        command = commands.add_parser(action)
        command.add_argument("title", metavar="TÍTULO")
        if action in ("ler", "restaurar", "comparar"):
            command.add_argument("--version", type=int, required=action != "ler")
        if action in ("salvar", "restaurar"):
            command.add_argument("--base", type=int, help="Versão esperada, 0 para criar")
    commands.add_parser("perguntar", help="Consultar o caderno em português").add_argument(
        "pedido", nargs="*")
    argv = sys.argv[1:]
    if len(argv) == 1 and " " in argv[0] and not argv[0].startswith("-"):
        argv.insert(0, "perguntar")
    args = parser.parse_args(argv)
    if args.action == "perguntar":
        try:
            pedido = " ".join(args.pedido) if args.pedido else input("Pedido: ")
            args = parser.parse_args(consulta(pedido))
        except (ValueError, EOFError) as exc:
            parser.error(str(exc) or "Informe um pedido")
    if args.action == "modelo-indicador":
        print(json.dumps(remediation.EXAMPLE, indent=2))
        return
    if args.action == "modelo":
        print(TEMPLATE, end="")
        return
    os.umask(0o077)
    folder = Path.home() / ".local/share/dany/notes"
    try:
        if args.action == "verificar-backup":
            print(check_copy(args.copia))
            return
        if folder.is_symlink() or (folder / "notes.sqlite3").is_symlink():
            raise ValueError("Link simbólico no caderno")
        if args.action in ("backup", "verificar", "plano-correcao") and not (folder / "notes.sqlite3").is_file():
            raise ValueError("Caderno ausente")
        if args.action == "plano-correcao":
            raw = sys.stdin.buffer.read(LIMIT + 1)
            path = (folder / "notes.sqlite3").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(path, uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                items = catalog.catalog(db, checked)["fichas"]
            report = catalog.plan(items, raw, args.validade_dias)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return
        if args.action == "buscar-local":
            path = (folder / "notes.sqlite3").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(path, uri=True)) as db:
                print(json.dumps(search(db, sys.stdin.read(2049)), ensure_ascii=False))
            return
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
                publish_copy(snapshot, args.destino)
    except (ValueError, OSError, sqlite3.Error, RecursionError) as exc:
        parser.exit(1, f"Erro no caderno — {exc}\n")
    print(result, end="" if args.action == "ler" else "\n")


if __name__ == "__main__":
    main()
