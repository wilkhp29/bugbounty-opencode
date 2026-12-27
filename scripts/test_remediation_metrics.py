import json
import sqlite3
from types import SimpleNamespace
import unittest

import remediation_metrics as metrics
import study_notes as notes


class Remediation(unittest.TestCase):
    def test_empty(self):
        result = metrics.summarize([])
        self.assertIsNone(result["percentual_verificado"])
        self.assertIsNone(result["media_dias_ate_correcao"])

    def test_invalid_records(self):
        for change in [dict(comprovante=None), dict(verificacao="2026-01-03"),
                       dict(decisao="duplicado"), dict(revisao=None), dict(evidencia=None),
                       dict(correcao="2026-01-01"), dict(extra=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                metrics.parse(json.dumps(metrics.EXAMPLE | change))

    def test_latest_only(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        def save(title, row, base=0):
            with db:
                notes.run(db, SimpleNamespace(action="salvar", title=title,
                          body=json.dumps(row), base=base))
        pending = metrics.EXAMPLE | dict(decisao="pendente", correcao=None,
            verificacao=None, referencia_correcao=None, comprovante=None)
        save("correcao/01", pending)
        save("correcao/01", metrics.EXAMPLE, 1)
        save("correcao/02", pending | dict(decisao="duplicado"))
        save("Aula", "nota livre")
        with db:
            result = json.loads(notes.run(db, SimpleNamespace(action="indicadores")))
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["decisoes"]["aceito"]["percentual"], 50)
        self.assertEqual(result["percentual_verificado"], 100)
        self.assertEqual(result["media_dias_ate_correcao"], 3)
        self.assertNotIn("DOC-", json.dumps(result))
