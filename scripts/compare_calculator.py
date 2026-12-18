"""Compare fixed local calculator trials. Never resumes a pre-existing session."""
import argparse
import json
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path

from check_local_calculator import CALCULATOR, PROMPT, classify, db

DELEGATE = (
    "Diagnóstico da calculadora local. Delegue a um único subagente general novo, "
    "sem executar diretamente. Repasse apenas a resposta dele, sem formatação. "
    "Não faça outras ações. Instrução para o subagente: " + PROMPT
)


def trial(folder, session, delegated):
    args = ["opencode", "run", "--agent", "Dany", "--archived"]
    if session:
        args.extend(["--session", session])
    subprocess.run(args + ["--", DELEGATE if delegated else PROMPT], cwd=folder,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=100, check=True)


def last_text(rows):
    return next((r["body"].strip() for r in reversed(rows)
                 if r["role"] == "assistant" and r["kind"] == "text"), "")


def compare(conn, delegate_only=False):
    from check_local_calculator import check_rows, turn_rows

    with tempfile.TemporaryDirectory(prefix="calc-compare-") as folder:
        Path(folder, "calculadora.py").write_text(CALCULATOR, encoding="utf-8")
        parent = None
        passed = True
        for label in (("new_child",) if delegate_only else ("fresh", "reused", "new_child")):
            delegated = label == "new_child"
            trial(folder, parent, delegated)
            roots = conn.execute(
                "SELECT id FROM session_v2 WHERE directory=? AND parent_id IS NULL",
                (folder,),
            ).fetchall()
            if len(roots) != 1 or (parent and parent != roots[0]["id"]):
                raise ValueError("session mismatch")
            parent = roots[0]["id"]
            rows = turn_rows(conn, parent)
            if not delegated:
                status = check_rows(rows, folder)
                passed &= status == "verified"
                print(json.dumps({label: status}), flush=True)
                continue
            children = conn.execute(
                "SELECT id FROM session_v2 WHERE parent_id=? AND agent='general' AND directory=?",
                (parent, folder),
            ).fetchall()
            calls = [json.loads(row["part"]) for row in rows if row["kind"] == "tool"]
            report = {"children": len(children), "parent": classify(rows)["status"],
                      "delivered": False, "verified": False}
            if len(children) == 1:
                child = turn_rows(conn, children[0]["id"])
                report["calculator"] = check_rows(child, folder)
                report["delivered"] = (report["calculator"] == "verified"
                                       and last_text(child) == last_text(rows))
                report["verified"] = (
                    report["delivered"] and report["parent"] == "tool_completed"
                    and len(calls) == 1 and calls[0].get("name") == "subagent"
                )
            passed &= report["verified"]
            print(json.dumps({label: report}), flush=True)
        return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delegate-only", action="store_true",
                        help="Run only the fixed calculator via a fresh subagent")
    options = parser.parse_args()
    try:
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            raise SystemExit(0 if compare(conn, options.delegate_only) else 1)
    except (sqlite3.Error, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(type(exc).__name__) from None
