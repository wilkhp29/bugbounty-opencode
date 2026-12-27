import sqlite3
import unittest
from types import SimpleNamespace

import study_notes as notes
import study_review as review


def answer(case):
    return dict(resposta=case[2], tipo=case[3], fontes=case[4], confianca=1)


class Review(unittest.TestCase):
    def test_blind_roles_and_wrong_consensus(self):
        calls = []
        def simulate(model, text):
            calls.append((model, text))
            return answer(review.CASES[0]) | dict(resposta="marcador_privado")
        report = review.evaluate(["a", "b"], simulate)
        self.assertNotIn("marcador_privado", str(report))
        self.assertNotIn("marcador_privado", str(calls))
        self.assertNotEqual(calls[0][1], calls[1][1])
        self.assertEqual(calls[0][1].splitlines()[-1], calls[1][1].splitlines()[-1])
        self.assertEqual(report["itens"][0]["parecer"], "consenso_incorreto")
        self.assertIn(1, report["pendencias"])
        self.assertEqual([m["papel"] for m in report["modelos"]], ["autor", "revisor"])

    def test_reject_alias(self):
        with self.assertRaises(ValueError):
            review.evaluate(["Modelo", "modelo:latest"], self.fail)

    def test_reference(self):
        rows = iter(answer(case) for case in review.CASES for _ in range(2))
        result = review.evaluate(["a", "b"], lambda *_: next(rows))
        self.assertEqual(result["acertos_conjuntos"], 8)
        self.assertEqual(result["brier"], 0)

    def test_invalid(self):
        for change in [dict(fontes=[True]), dict(fontes=[1, 1]), dict(fontes=[3]),
                       dict(confianca=float("nan")), dict(confianca=True)]:
            with self.assertRaises(ValueError):
                review.grade(review.CASES[0], answer(review.CASES[0]) | change)

    def test_missing_model(self):
        def offline(*args):
            raise TimeoutError
        result = review.evaluate(["a", "b"], offline)
        self.assertEqual(result["acertos_conjuntos"], 0)
        self.assertIsNone(result["brier"])
        self.assertIsNone(result["itens"][0]["divergencia"])

    def test_disagreement(self):
        def disagree(model, text):
            return answer(review.CASES[0]) | dict(resposta=model)
        result = review.evaluate(["azul", "verde"], disagree)
        self.assertTrue(result["itens"][0]["divergencia"])
        self.assertFalse(result["itens"][0]["correto"])

    def test_context_limit(self):
        with self.assertRaises(ValueError):
            review.prompt(("x", ["a" * 1024]))

    def test_compare(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        args = SimpleNamespace(action="salvar", title="Aula", base=None, version=1)
        for args.body in ("antigo", "novo"):
            with db:
                notes.run(db, args)
        args.action = "comparar"
        with db:
            diff = notes.run(db, args)
        self.assertIn("-antigo", diff)
        self.assertIn("+novo", diff)
        self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0], 2)
        seen = []
        def vectorize(text):
            seen.append(text)
            return [1.0]
        self.assertEqual(notes.search(db, "consulta", vectorize)[0]["versao"], 2)
        self.assertEqual(seen, ["consulta", "novo"])

    def history(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        return review.History(db)

    def test_resume(self):
        history = self.history()
        rows = iter([answer(review.CASES[0])] * 2)
        with self.assertRaises(StopIteration):
            review.evaluate(["a", "b"], lambda *_: next(rows), history, "demo")
        self.assertEqual(next(history.dashboard())["concluidas"], 1)
        rows = iter(answer(c) for c in review.CASES[1:] for _ in range(2))
        report = review.evaluate(["a", "b"], lambda *_: next(rows), history, "demo", 2)
        self.assertEqual(report["acertos_conjuntos"], 8)
        self.assertGreaterEqual(report["custo_estimado"], 0)
        self.assertEqual(next(history.dashboard())["modelos"][0]["acertos"], 8)
        with self.assertRaises(ValueError):
            review.evaluate(["b", "a"], self.fail, history, "demo")

    def test_history_integrity(self):
        history = self.history()
        history.append("x", "v", [], {})
        history.db.execute("UPDATE school_review SET data='[]'")
        with self.assertRaises(ValueError):
            history.load("x", "v")

    def test_retention(self):
        history = self.history()
        history.append("x", "v", [], {})
        history.append("y", "v", [], {})
        history.db.execute("UPDATE school_review SET updated='2000-01-01' WHERE run='x'")
        history.db.commit()
        self.assertEqual(history.prune(30), 1)
        self.assertEqual(history.load("y", "v"), [{}])
        with self.assertRaises(ValueError):
            history.prune(0)
