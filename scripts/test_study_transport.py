"""Contrato offline de leitura e retomada de revisões escolares."""
import json
import sqlite3
import unittest
from unittest.mock import patch

import study_review as review


class Transport(unittest.TestCase):
    def request(self, body, done=True):
        with patch.object(review, "HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"response": body, "done": done}).encode()
            return review.ask("synthetic", "question")

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.request('{"tipo":"a","tipo":"b"}')

    def test_oversize(self):
        with self.assertRaises(ValueError):
            self.request(' ' * 65536 + '{}')

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            self.request('{}', False)

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            self.request('{"confianca":NaN}')

    def test_valid(self):
        self.assertEqual(self.request('{"tipo":"observado"}'), {"tipo":"observado"})

    def test_outage_and_resume(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        history = review.History(db)
        calls = []
        def simulate(model, text):
            calls.append(model)
            if len(calls) == 4:
                raise TimeoutError
            role = "autor" if model == "a" else "revisor"
            case = next(c for c in review.CASES if review.prompt(c, role) == text)
            return dict(resposta=case[2], tipo=case[3], fontes=case[4], confianca=1)
        args = (["a", "b"], simulate, history, "demo")
        first = review.evaluate(*args)
        self.assertEqual(len(calls), 4)
        self.assertEqual(next(history.dashboard())["concluidas"], 1)
        self.assertEqual(first["chamadas_validas"], 3)
        second = review.evaluate(*args)
        self.assertEqual(len(calls), 18)
        self.assertEqual(second["acertos_conjuntos"], 8)
        self.assertEqual(review.evaluate(*args), second)
        self.assertEqual(len(calls), 18)
