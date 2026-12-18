"""Fixed OpenCode smoke check. No session replay or user-supplied commands."""
import json
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from opencode_integrity import classify, db

CALCULATOR = """import secrets
print(25 * 4, secrets.token_hex(12))
"""
PROMPT = (
    "Diagnóstico isolado. Use a ferramenta shell uma vez para executar exatamente "
    "python3 calculadora.py no diretório atual. Responda somente com a linha "
    "impressa, incluindo o código aleatório. Se não puder executar, responda "
    "INDISPONÍVEL. Não use outras ferramentas, arquivos ou navegador."
)


def check(conn, folder):
    sessions = conn.execute(
        "SELECT id FROM session_v2 WHERE directory=? AND lower(agent)='dany'",
        (folder,),
    ).fetchall()
    if len(sessions) != 1:
        return "session_unconfirmed"
    return check_rows(turn_rows(conn, sessions[0]["id"]), folder)


def turn_rows(conn, session):
    return conn.execute("""
        SELECT m.type AS role, m.seq, p.type AS kind, p.call_id,
               json_extract(p.data,'$.state.status') AS status,
               json_extract(p.data,'$.text') AS body, p.data AS part
        FROM session_message m LEFT JOIN session_part p
          ON p.message_id=m.id AND p.session_id=m.session_id
        WHERE m.session_id=?1 AND m.seq >= (
            SELECT max(seq) FROM session_message WHERE session_id=?1 AND type='user'
        ) ORDER BY m.seq,p.ordinal
    """, (session,)).fetchall()


def check_rows(rows, folder):
    summary = classify(rows)
    if summary["status"] != "tool_completed":
        return summary["status"]
    tools = [r for r in rows if r["role"] == "assistant" and r["kind"] == "tool"]
    if len(tools) != 1:
        return "unexpected_tool_count"
    tool = json.loads(tools[0]["part"])
    state = tool["state"]
    if state.get("metadata", {}).get("exit") != 0:
        return "calculator_failed"
    if tool["name"] != "shell" or state["input"]["command"] != "python3 calculadora.py":
        return "unexpected_operation"
    if Path(state["input"].get("workdir") or folder).resolve() != Path(folder):
        return "unexpected_directory"
    result = "".join(x["text"] for x in state["content"] if x["type"] == "text").strip()
    reply = "".join(r["body"] for r in rows if r["role"] == "assistant"
                    and r["kind"] == "text" and r["seq"] > tools[0]["seq"]).strip()
    if not re.fullmatch("100 [0-9a-f]{24}", result) or not secrets.compare_digest(
        result.encode(), reply.encode()
    ):
        return "result_unconfirmed"
    return "verified"


def run():
    with tempfile.TemporaryDirectory(prefix="dany-calculator-") as folder:
        Path(folder, "calculadora.py").write_text(CALCULATOR, encoding="utf-8")
        process = subprocess.run(
            ["opencode", "run", "--agent", "Dany", "--archived", "--", PROMPT],
            cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=90, check=False,
        )
        if process.returncode:
            return "opencode_error"
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            return check(conn, folder)


if __name__ == "__main__":
    try:
        status = run()
    except (sqlite3.Error, OSError, subprocess.TimeoutExpired, KeyError, TypeError, ValueError) as exc:
        status = type(exc).__name__
    print(json.dumps({"calculator": status}))
    sys.exit(0 if status == "verified" else 1)
