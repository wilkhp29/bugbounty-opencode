import sqlite3
import tempfile
import unittest
from pathlib import Path

from cleanup_audit import record


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.ref = record(self.db, "iniciar")["id"]

    def test_retry_and_privacy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-sample"
            path.write_text("private-content")
            self.assertEqual(record(self.db, "verificar", self.ref, path)["estado"], "falha")
            self.assertEqual(path.read_text(), "private-content")
            self.assertEqual(len(record(self.db, "pendencias")), 1)
            path.unlink()
            record(self.db, "verificar", self.ref, path)
            self.assertEqual(record(self.db, "pendencias"), [])
            events = record(self.db, "historico", self.ref)
            self.assertEqual([e["estado"] for e in events],
                             ["pendente", "falha", "ausencia_verificada"])
            self.assertNotIn("private-", "".join(self.db.iterdump()))

    def test_declaration(self):
        self.assertEqual(record(self.db, "declarar", self.ref)["estado"], "remocao_declarada")
        with self.assertRaises(ValueError):
            record(self.db, "falha", self.ref)

    def test_missing_parent_and_dangling_link(self):
        with tempfile.TemporaryDirectory() as directory:
            link = Path(directory) / "link"
            link.symlink_to("absent")
            for path in (link, Path(directory) / "missing/file", None):
                self.assertEqual(record(self.db, "verificar", self.ref, path)["estado"], "falha")
