import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace
import unittest

import remediation_catalog as catalog
import study_notes as notes


class Catalog(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.row = json.loads((Path(__file__).resolve().parents[1] / "docs/remediacao/curl.json").read_text())
        self.title = catalog.PREFIX + self.row["cve"]

    def save(self, base, **changes):
        with self.db:
            notes.run(self.db, SimpleNamespace(action="salvar", title=self.title,
                      base=base, body=json.dumps(self.row | changes)))

    def report(self, cwe=None):
        with self.db:
            return json.loads(notes.run(self.db, SimpleNamespace(action="catalogo", cwe=cwe)))

    def test_versions(self):
        self.save(0)
        self.assertIsNone(self.report()["percentual_aprovado_entre_revisadas"])
        self.save(1, parecer="aprovada", revisao="REV-01")
        self.assertEqual(self.report("CWE-122")["aprovadas"], 1)
        self.assertEqual(self.report("CWE-1")["total"], 0)
        self.save(2, parecer="rejeitada", revisao="REV-02")
        self.assertEqual(self.report()["percentual_aprovado_entre_revisadas"], 0)
        self.assertEqual(self.report()["fichas"][0]["versao"], 3)

    def test_validation(self):
        for change in [dict(cwe="x"), dict(cve="CVE-2020-1234"), dict(parecer="aprovada"),
                       dict(consulta="9999-01-01"), dict(patch="https://user@example.org/a"),
                       dict(boletim="http://example.org"), dict(extra=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save(0, **change)

    def test_integrity(self):
        self.save(0)
        with self.db:
            self.db.execute("UPDATE notes SET checksum='invalid'")
        with self.assertRaises(ValueError):
            self.report()

    def test_plan_uses_latest_only(self):
        self.save(0, parecer="aprovada", revisao="REV-01")
        raw = b"cve-2023-38545\nCVE-2023-38545\nCVE-2000-0001"
        result = catalog.plan(self.report()["fichas"], raw)
        self.assertEqual(result["repetidas"], 1)
        self.assertEqual(result["recomendacoes"][0]["revisao"], "REV-01")
        self.assertEqual(result["pendencias"][0]["motivo"], "sem_ficha")
        self.save(1, parecer="rejeitada", revisao="REV-02")
        result = catalog.plan(self.report()["fichas"], raw)
        self.assertEqual(result["recomendacoes"], [])
        self.assertEqual(result["pendencias"][0]["motivo"], "rejeitada")
        self.assertNotIn(self.row["correcao"], json.dumps(result, ensure_ascii=False))

    def test_plan_age(self):
        self.save(0, consulta="2024-01-01", parecer="aprovada", revisao="REV-01")
        result = catalog.plan(self.report()["fichas"], b"CVE-2023-38545", 30)
        self.assertEqual(result["pendencias"][0]["motivo"], "revisar_data")
        self.assertFalse(result["recomendacoes"])

    def test_plan_invalid_input(self):
        for raw in (b"", b"CVE-2023-38545 extra", b"x"*65537):
            with self.assertRaises(ValueError):
                catalog.plan([], raw)
