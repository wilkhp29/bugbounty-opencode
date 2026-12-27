"""Registro local de limpeza sem nomes, caminhos ou conteúdo dos arquivos."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import uuid
import warnings


def absent(name):
    if not name or not os.path.isabs(name) or not os.path.basename(name):
        return False
    try:
        os.lstat(name)
    except FileNotFoundError:
        return os.path.isdir(os.path.dirname(name))
    except (OSError, ValueError):
        return False
    return False


def record(db, action, ref=None, name=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS cleanup (
            seq INTEGER PRIMARY KEY, ref TEXT NOT NULL, state TEXT NOT NULL,
            utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        if action == "historico":
            rows = db.execute("SELECT state,utc FROM cleanup WHERE ref=? ORDER BY seq", (ref,))
            events = [dict(estado=state, utc=utc) for state, utc in rows]
            if not events:
                raise ValueError("Registro ausente")
            return events
        if action in ("listar", "pendencias"):
            return [dict(id=rid, estado=state, utc=utc) for rid, state, utc in db.execute(
                """SELECT ref,state,utc FROM cleanup WHERE seq IN
                   (SELECT max(seq) FROM cleanup GROUP BY ref) ORDER BY seq""")
                    if action == "listar" or state in ("pendente", "falha")]
        if action == "iniciar":
            ref = uuid.uuid4().hex
            state = "pendente"
        else:
            previous = db.execute("SELECT state FROM cleanup WHERE ref=? ORDER BY seq DESC LIMIT 1",
                                  (ref,)).fetchone()
            if previous is None or previous[0] not in ("pendente", "falha"):
                raise ValueError("Registro ausente ou já encerrado")
            if action == "verificar" and not absent(name):
                action = "falha"
            state = {"falha": "falha", "declarar": "remocao_declarada",
                     "verificar": "ausencia_verificada"}[action]
        db.execute("INSERT INTO cleanup(ref,state) VALUES (?,?)", (ref, state))
        return dict(id=ref, estado=state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("iniciar", "listar", "historico", "pendencias", "falha", "declarar", "verificar"):
        command = commands.add_parser(action)
        if action not in ("listar", "iniciar", "pendencias"):
            command.add_argument("id")
    args = parser.parse_args()
    os.umask(0o077)
    folder = Path.home() / ".local/share/dany/cleanup"
    path = folder / "events.sqlite3"
    try:
        if folder.is_symlink() or path.is_symlink():
            raise ValueError("Destino inválido")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        name = None
        if args.action == "verificar":
            import getpass
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                try:
                    name = getpass.getpass("Caminho absoluto do temporário, sem eco: ")
                except getpass.GetPassWarning:
                    raise ValueError("Terminal sem entrada privada") from None
        with closing(sqlite3.connect(path)) as db:
            result = record(db, args.action, getattr(args, "id", None), name)
        print(json.dumps(result))
        if args.action == "verificar" and result["estado"] == "falha":
            raise SystemExit(1)
    except (OSError, ValueError, sqlite3.Error, EOFError):
        parser.exit(1, "Não foi possível concluir a operação. Nenhuma limpeza confirmada.\n")


if __name__ == "__main__":
    main()
