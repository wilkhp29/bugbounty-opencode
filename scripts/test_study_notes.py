from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from dany_health import usage


class Notes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = dict(os.environ, HOME=tmp.name)
        self.path = Path(tmp.name) / ".local/share/dany/notes/notes.sqlite3"

    def call(self, *args, body="", code=0):
        result = subprocess.run(
            [sys.executable, Path(__file__).with_name("study_notes.py"), *args],
            input=body, text=True, capture_output=True, env=self.env, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def test_restart_and_restore(self):
        self.call("salvar", "a", body="lição\n")
        self.call("salvar", "a", body="nova")
        self.call("restaurar", "a", "--version", "1")
        self.assertEqual(self.call("ler", "a"), "lição\n")
        self.assertEqual(self.call("ler", "a", "--version", "2"), "nova")
        self.assertIn("3 versões", self.call("verificar"))
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)

    def test_duplicate_and_stale(self):
        self.call("salvar", "a", "--base", "0", body="um")
        self.call("salvar", "a", body="um")
        self.call("salvar", "a", "--base", "0", body="dois", code=1)
        self.assertIn('"a": 1', self.call("listar"))

    def test_crash(self):
        self.call("salvar", "a", body="original")
        subprocess.run([sys.executable, "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('BEGIN IMMEDIATE')
db.execute('DELETE FROM notes')
os._exit(0)
""", self.path], check=True)
        self.assertEqual(self.call("ler", "a"), "original")

    def test_corruption(self):
        self.call("salvar", "a", body="original")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE notes SET body='alterado'")
        self.call("verificar", code=1)
        self.assertEqual(self.call("ler", "a", code=1), "")

    def test_invalid(self):
        self.call("ler", "ausente", code=1)
        for body in (" ", "x" * 65537):
            self.call("salvar", "a", body=body, code=1)
        self.assertEqual(self.call("listar"), "{}\n")

    def test_backup(self):
        self.call("salvar", "a", body="texto")
        copy = self.path.with_name("copia.sqlite3")
        self.call("backup", copy)
        self.call("backup", copy, code=1)
        with closing(sqlite3.connect(copy)) as db:
            self.assertEqual(db.execute("SELECT body FROM notes").fetchone(), ("texto",))

    def test_schema(self):
        self.call("listar")
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA user_version=2")
        self.call("listar", code=1)

    def test_budget(self):
        for n, level in [(None, "unknown"), (79, "normal"), (80, "warning"),
                         (99, "warning"), (100, "limit"), (120, "limit")]:
            result = usage({"latest": n, "budget": 100})
            self.assertEqual(result, {"percent": n, "level": level})


if __name__ == "__main__":
    unittest.main()
