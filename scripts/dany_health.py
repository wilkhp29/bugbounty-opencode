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


def session_health(conn, sid):
    result = {}
    try:
        parent, children, failed, unknown = conn.execute("""
            SELECT p.idle_outcome, count(c.id),
                   count(CASE WHEN c.idle_outcome='failed' THEN 1 END),
                   count(CASE WHEN c.id IS NOT NULL AND
                     coalesce(c.idle_outcome,'') NOT IN ('succeeded','failed') THEN 1 END)
            FROM session_v2 p LEFT JOIN session_v2 c ON c.parent_id=p.id
            WHERE p.id=? GROUP BY p.id,p.idle_outcome
        """, (sid,)).fetchone()
        result.update(parent=parent if parent in ("succeeded", "failed") else "unknown",
                      children=children, children_failed=failed, children_unknown=unknown)
    except sqlite3.Error:
        result["parent"] = "unavailable"
    try:
        errors, missing = conn.execute("""
            SELECT count(*), count(CASE WHEN
                lower(json_extract(data,'$.state.error')) LIKE '%file%not found%'
                OR lower(json_extract(data,'$.state.error')) LIKE '%no such file%'
                THEN 1 END)
            FROM session_part WHERE session_id=? AND type='tool'
              AND json_extract(data,'$.state.status')='error'
        """, (sid,)).fetchone()
        result.update(tool_errors=errors, possible_missing_files=missing)
    except sqlite3.Error:
        result["tool_errors"] = None
    return result


def profile(conn, budget=32000, context_only=False, directory=None):
    query = """SELECT id, directory FROM session_v2
        WHERE lower(agent)='dany' AND parent_id IS NULL AND time_archived IS NULL"""
    params = ()
    if directory:
        query += " AND directory=?"
        params = (str(Path(directory).resolve()),)
    query += " ORDER BY time_updated DESC LIMIT 1"
    row = conn.execute(query, params).fetchone()
    if not row:
        return {"available": False, "reason": "no matching Dany session",
                "directory_filter": str(Path(directory).resolve()) if directory else None}
    sid = row["id"]
    session_directory = row["directory"]
    context = context_summary(conn, sid, budget)
    context.update(usage(context))
    context["compactions"] = conn.execute(
        "SELECT count(*) FROM session_message WHERE session_id=? AND type='compaction'",
        (sid,)).fetchone()[0]
    if context["latest"] is not None:
        balance = budget - context["latest"]
        context.update(remaining_tokens=max(0, balance), excess_tokens=max(0, -balance))
    metadata = {"session_directory": session_directory,
                "directory_filter": str(Path(directory).resolve()) if directory else None}
    if context_only:
        return dict(available=True, context=context, **metadata)
    health = session_health(conn, sid)
    try:
        return dict(available=True, context=context, session=health,
                    privacy_available=True, **metadata,
                    **message_stats(conn, sid))
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        return dict(available=True, context=context, session=health, privacy_available=False)


def message_stats(conn, sid):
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
            if current is not None or group:
                report = classify(group)
                counts[report["status"]] += 1
                sensitive_assistant += report["sensitive_messages"]
            current = item["seq"]
            group = []
            sensitive_user += int(bool(SENSITIVE.search(normalized(item["body"] or ""))))
        elif current is not None or item["role"] == "assistant":
            group.append(item)
    if current is not None or group:
        report = classify(group)
        counts[report["status"]] += 1
        sensitive_assistant += report["sensitive_messages"]
    return dict(turns=counts, user_privacy_flags=sensitive_user,
                assistant_privacy_flags=sensitive_assistant)


def read(path, handler):
    try:
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=2)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("BEGIN")
            return handler(conn)
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        return {"available": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=32000, help="Local token budget")
    parser.add_argument("--context-only", action="store_true",
                        help="Read only session metadata and token counts, skip message text and router")
    parser.add_argument("--directory", default=str(Path.cwd()),
                        help="Only include root Dany sessions for this exact project directory")
    parser.add_argument("--all-directories", action="store_true",
                        help="Do not filter sessions by directory")
    args = parser.parse_args()
    if args.budget <= 0:
        parser.error("--budget must be positive")
    directory = None if args.all_directories else args.directory
    oc = read(db, lambda conn: profile(conn, args.budget, args.context_only,
                                       directory=directory))
    gateway = ({"skipped": True} if args.context_only else
               read(Path.home()/".9router/db/data.sqlite", router))
    alerts = []
    session = oc.get("session", {})
    if session and (session.get("parent") == "unavailable" or session.get("tool_errors") is None):
        alerts.append("session_metrics_unavailable")
    if session.get("parent") == "failed":
        alerts.append("parent_failed")
    if session.get("parent") == "unknown":
        alerts.append("parent_outcome_unknown")
    if oc.get("turns", {}).get("execution_unconfirmed"):
        alerts.append("execution_unconfirmed")
    if session.get("children_failed"):
        alerts.append("child_failed")
    if session.get("children_unknown"):
        alerts.append("child_outcome_unknown")
    if session.get("tool_errors"):
        alerts.append("tool_errors")
    if session.get("possible_missing_files"):
        alerts.append("possible_missing_file")
    if not oc["available"]:
        alerts.append("session_unavailable")
    if oc.get("privacy_available") is False:
        alerts.append("privacy_unavailable")
    if oc.get("privacy_available"):
        if oc["turns"].get("transcript_in_text") or oc["turns"].get("mixed"):
            alerts.append("transcript_in_text")
        if oc["user_privacy_flags"] or oc["assistant_privacy_flags"]:
            alerts.append("possible_private_data")
    if oc["available"]:
        if oc["context"]["level"] == "warning":
            alerts.append("context_near_budget")
        elif oc["context"]["level"] == "limit":
            alerts.append("context_budget")
        if oc["context"]["level"] == "unknown":
            alerts.append("context_unknown")
        if oc["context"]["over_budget"] and oc["context"]["level"] != "limit":
            alerts.append("context_budget_history")
    if not args.context_only and not gateway.get("samples"):
        alerts.append("router_unavailable")
    elif gateway.get("samples", 0) > gateway.get("statuses", {}).get("ok", 0):
        alerts.append("router_non_ok")
    unavailable = {"session_unavailable", "session_metrics_unavailable", "privacy_unavailable", "context_unknown",
                   "router_unavailable"}
    code = 2 if unavailable.intersection(alerts) else int(bool(alerts))
    print(json.dumps(dict(opencode=oc, router=gateway, alerts=alerts,
                          diagnostic_status=("ok", "warning", "incomplete")[code]), indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
