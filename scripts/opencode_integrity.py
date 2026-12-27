"""Read-only OpenCode v2 diagnostics. Emit counts only, never transcripts."""
import argparse
import json
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from pathlib import Path

db = Path.home() / ".local/share/opencode/opencode.db"
MARKER = re.compile(
    r"(?:\[\s*(assistant\s+tool\s+call|tool\s+result)\s*\]|<\s*(tool_call|tool_result)\s*>)", re.I
)


SENSITIVE = re.compile(
    r"""(?ix)
    \b(?:password|passwd|senha|(?:client[-_ ]?)?secret|api[-_ ]?key|(?:access[-_ ]?|refresh[-_ ]?|auth[-_ ]?|id[-_ ]?)?token|authorization|cookie|session[-_ ]?id|csrf)
    ["']?\s*[:=]\s*\S
    |\b(?:senha|password|passwd|token)\s+(?:é|is)\s+\S+
    |\bbearer\s+\S+
    |\bbasic\s+[A-Za-z0-9+/]{12,}={0,2}
    |\b(?:sk-|ghp_|github_pat_|AKIA)[\w-]{12,}
    |\beyJ[\w-]+\.[\w-]+\.[\w-]+
    |-----BEGIN\s+[A-Z ]*PRIVATE\s+KEY-----
    |\b[\w.+-]{1,64}@[\w.-]{1,253}\.\w+
    |https?://[^/\s]+:[^/\s]+@
    """
)


def normalized(text):
    if text.isascii():
        return text
    return "".join(ch for ch in unicodedata.normalize("NFKC", text)
                   if unicodedata.category(ch) != "Cf")


def guarded_output():
    # Hold the entire turn: a marker can arrive after a plausible introduction.
    raw = sys.stdin.buffer.read(4_194_305)
    if len(raw) > 4_194_304:
        print("Saída bloqueada: limite excedido.", file=sys.stderr)
        return 2
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return 2
    if not text.strip() or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", text):
        print("Saída vazia ou com controles de terminal.", file=sys.stderr)
        return 2
    clean = normalized(text)
    if SENSITIVE.search(clean):
        print("Saída bloqueada: possível dado sensível.", file=sys.stderr)
        return 1
    if MARKER.search(clean):
        print("Saída bloqueada: transcrição de ferramenta em texto. Não reexecutar.", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(raw)
    return 0


query = """
WITH recent AS (
    SELECT id, session_id FROM session_message
    WHERE type='assistant' AND lower(json_extract(data,'$.agent'))='dany'
    ORDER BY time_created DESC LIMIT 500
), turns AS (
    SELECT r.id,
           max(CASE WHEN p.type='text' AND
               has_marker(json_extract(p.data,'$.text'))
               THEN 1 ELSE 0 END) AS marker,
           count(CASE WHEN p.type='tool' AND p.call_id IS NOT NULL THEN 1 END) AS calls
    FROM recent r LEFT JOIN session_part p
      ON p.message_id=r.id AND p.session_id=r.session_id
    GROUP BY r.id
)
SELECT count(*) AS messages, coalesce(sum(calls),0) AS structured_calls,
       coalesce(sum(marker),0) AS suspect_messages,
       count(CASE WHEN marker=1 AND calls=0 THEN 1 END) AS suspect_without_call
FROM turns
"""


def context_summary(conn, session, budget):
    # One sample per model call. Cache reads count toward context, not new text.
    stats = dict(samples=0, missing=0, latest=None, peak=None, budget=budget, over_budget=0)
    for row in conn.execute("""
        SELECT CASE WHEN json_valid(data) THEN
            CASE WHEN json_type(data,'$.tokens.input')='integer'
                  AND json_type(data,'$.tokens.cache.read')='integer'
                  AND json_type(data,'$.tokens.cache.write')='integer'
                 THEN json_extract(data,'$.tokens.input','$.tokens.cache.read',
                                   '$.tokens.cache.write') END
            END
        FROM session_message WHERE session_id=? AND type='assistant' ORDER BY seq
    """, (session,)):
        counts = json.loads(row[0]) if row[0] else None
        if not counts or any(type(x) is not int or x < 0 or x > 2**63 - 1 for x in counts):
            stats["missing"] += 1
            stats["latest"] = None
            continue
        total = sum(counts)
        stats["samples"] += 1
        stats["latest"] = total
        stats["peak"] = max(stats["peak"] or 0, total)
        stats["over_budget"] += total >= budget
    return stats


def audit_turns(conn, session, history=False, budget=32000):
    conn.execute("BEGIN")
    context = context_summary(conn, session, budget)
    rows = conn.execute("""
        SELECT m.type AS role, m.seq, p.type AS kind, p.call_id,
               CASE WHEN p.type='tool' THEN json_extract(p.data,'$.state.status') END AS status,
               CASE WHEN m.type='assistant' AND p.type='text'
                    THEN json_extract(p.data,'$.text') END AS body
        FROM session_message m LEFT JOIN session_part p
          ON p.message_id=m.id AND p.session_id=m.session_id
        WHERE m.session_id=? AND m.seq >= CASE WHEN ? THEN -1 ELSE (
            SELECT max(seq) FROM session_message WHERE session_id=? AND type='user'
        ) END ORDER BY m.seq,p.ordinal
    """, (session, history, session))
    summary = {}
    private = 0
    total = 0
    result = None

    def collect(group):
        nonlocal private, total, result
        result = classify(group)
        key = result["status"]
        if key == "transcript_in_text" and result["calls"]:
            key = "mixed"
        summary[key] = summary.get(key, 0) + 1
        private += result["sensitive_messages"]
        total += 1

    current = None
    group = []
    for row in rows:
        if row["role"] == "user" and row["seq"] != current:
            if current is not None:
                collect(group)
            current = row["seq"]
            group = []
        elif current is not None and row["role"] != "user":
            group.append(row)
    if current is not None:
        collect(group)
    if result is None:
        print(json.dumps({"status": "unknown_or_busy"}))
        return 2
    if history:
        print(json.dumps(dict(turns=total, counts=summary, sensitive_messages=private,
                              context=context)))
        return int(bool(private or "mixed" in summary or "transcript_in_text" in summary))
    result["context"] = context
    print(json.dumps(result))
    status = result["status"]
    return 0 if status == "tool_completed" else 2 if status == "unknown_or_busy" else 1


def classify(rows):
    fragments = {}
    invalid = False
    calls = {}
    markers = {"calls_in_text": 0, "results_in_text": 0}
    idle = False
    for row in rows:
        idle = row["role"] == "idle"
        if row["role"] != "assistant":
            continue
        if row["kind"] == "text":
            fragments.setdefault(row["seq"], []).append(row["body"] or "")
        if row["kind"] == "tool":
            key = row["call_id"]
            if not key or (key in calls and calls[key] != row["status"]):
                invalid = True
            if key:
                calls[key] = row["status"]
    private = 0
    for parts in fragments.values():
        clean = normalized("".join(parts))
        private += int(bool(SENSITIVE.search(clean)))
        for match in MARKER.finditer(clean):
            label = (match[1] or match[2]).lower()
            key = "calls_in_text" if label.startswith(("assistant", "tool_call")) else "results_in_text"
            markers[key] += 1
    done = sum(s == "completed" for s in calls.values())
    if any(markers.values()):
        status = "transcript_in_text"
    elif private:
        status = "sensitive_text"
    elif not idle:
        status = "unknown_or_busy"
    elif invalid or not calls or done != len(calls):
        status = "execution_unconfirmed"
    else:
        status = "tool_completed"
    return dict(status=status, calls=len(calls), completed=done, sensitive_messages=private, **markers)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--guard-stdin", action="store_true",
                      help="Hold a plain text reply until EOF and block transcript markers")
    mode.add_argument("--session", help="Check the last turn expecting a tool call")
    mode.add_argument("--history", metavar="SESSION", help="Count turn types without exporting text")
    parser.add_argument("--budget", type=int, default=32000,
                        help="Advisory context threshold for session/history reports")
    args = parser.parse_args()
    if args.budget < 1:
        parser.error("--budget must be positive")
    if args.guard_stdin:
        return guarded_output()
    try:
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=2)) as conn:
            conn.create_function("has_marker", 1, lambda body: int(bool(MARKER.search(normalized(body or "")))))
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            if args.session or args.history:
                return audit_turns(conn, args.session or args.history, bool(args.history), args.budget)
            report = dict(conn.execute(query).fetchone())
    except sqlite3.Error as error:
        print(json.dumps({"error": type(error).__name__}))
        return 2
    print(json.dumps(report))
    if not report["messages"]:
        return 2
    return int(report["suspect_messages"] > 0)


if __name__ == "__main__":
    sys.exit(main())
