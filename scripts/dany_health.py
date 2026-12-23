"""Private, read-only health snapshot. Never prints message text or identifiers."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from opencode_integrity import db, classify, context_summary, normalized, SENSITIVE


def router(conn):
    statuses = Counter()
    changes = 0
    previous = None
    for provider, model, status in conn.execute("""
        SELECT provider, model, status FROM usageHistory
        ORDER BY timestamp DESC, id DESC LIMIT 100
    """):
        route = (provider, model)
        changes += int(previous is not None and previous != route)
        previous = route
        statuses[str(status) if str(status) in {"ok", "429", "503"} else "other"] += 1
    return dict(samples=sum(statuses.values()), statuses=statuses, route_changes=changes)


def usage(context):
    latest = context["latest"]
    budget = context["budget"]
    if latest is None:
        return {"percent": None, "level": "unknown"}
    level = "normal"
    if latest >= budget:
        level = "limit"
    elif latest * 5 >= budget * 4:
        level = "warning"
    return {"percent": round(100 * latest / budget, 2), "level": level}


def profile(conn, budget=32000):
    row = conn.execute("""SELECT id FROM session_v2
        WHERE lower(agent)='dany' AND parent_id IS NULL AND time_archived IS NULL
        ORDER BY time_updated DESC LIMIT 1""").fetchone()
    if not row:
        return {"available": False}
    sid = row[0]
    counts = Counter()
    sensitive_user = 0
    sensitive_assistant = 0
    current = None
    group = []
    for item in conn.execute("""
        SELECT m.seq,m.type AS role,p.type AS kind,p.call_id,
            CASE WHEN p.type='tool' THEN json_extract(p.data,'$.state.status') END AS status,
            CASE WHEN m.type='assistant' AND p.type='text' THEN json_extract(p.data,'$.text')
                 WHEN m.type='user' THEN json_extract(m.data,'$.text') END AS body
        FROM session_message m LEFT JOIN session_part p
        ON m.id=p.message_id AND m.session_id=p.session_id
        WHERE m.session_id=? ORDER BY m.seq,p.ordinal
    """, (sid,)):
        if item["role"] == "user":
            if item["seq"] == current:
                continue
            if current is not None:
                report = classify(group)
                counts[report["status"]] += 1
                sensitive_assistant += report["sensitive_messages"]
            current = item["seq"]
            group = []
            sensitive_user += int(bool(SENSITIVE.search(normalized(item["body"] or ""))))
        elif current is not None:
            group.append(item)
    if current is not None:
        report = classify(group)
        counts[report["status"]] += 1
        sensitive_assistant += report["sensitive_messages"]
    context = context_summary(conn, sid, budget)
    context.update(usage(context))
    return dict(available=True, turns=counts, user_privacy_flags=sensitive_user,
                assistant_privacy_flags=sensitive_assistant,
                context=context)


def read(path, handler):
    try:
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=2)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("BEGIN")
            return handler(conn)
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        return {"available": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=32000, help="Local token budget")
    args = parser.parse_args()
    if args.budget <= 0:
        parser.error("--budget must be positive")
    oc = read(db, lambda conn: profile(conn, args.budget))
    gateway = read(Path.home()/".9router/db/data.sqlite", router)
    alerts = []
    if oc["available"]:
        if oc["turns"].get("transcript_in_text"):
            alerts.append("transcript_in_text")
        if oc["user_privacy_flags"] or oc["assistant_privacy_flags"]:
            alerts.append("possible_private_data")
        if oc["context"]["level"] == "warning":
            alerts.append("context_near_budget")
        elif oc["context"]["level"] == "limit":
            alerts.append("context_budget")
    if gateway.get("samples", 0) > gateway.get("statuses", {}).get("ok", 0):
        alerts.append("router_non_ok")
    print(json.dumps(dict(opencode=oc, router=gateway, alerts=alerts), indent=2))
    sys.exit(2 if not oc["available"] or not gateway.get("samples") else int(bool(alerts)))
