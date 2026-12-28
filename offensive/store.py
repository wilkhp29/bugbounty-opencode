"""Ledger local de campanha ofensiva (SQLite + contador de requisições).

Layout da campanha:
  <root>/scope.json        origem autorizada, política e orçamento de requisições
  <root>/offensive.sqlite3 evidências, candidatos, achados, cadeias e requisições
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requests (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  method TEXT NOT NULL,
  path TEXT NOT NULL,
  status INTEGER NOT NULL,
  bytes INTEGER NOT NULL,
  elapsed_ms INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS evidence (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, kind TEXT NOT NULL,
  summary TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS candidates (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, klass TEXT NOT NULL, title TEXT NOT NULL,
  method TEXT NOT NULL, path TEXT NOT NULL, evidence_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'candidate', oracle TEXT NOT NULL DEFAULT '',
  control TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '{}',
  finding_id TEXT
);
CREATE TABLE IF NOT EXISTS findings (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, klass TEXT NOT NULL, title TEXT NOT NULL,
  severity TEXT NOT NULL, method TEXT NOT NULL, path TEXT NOT NULL,
  evidence_id TEXT NOT NULL, summary TEXT NOT NULL, capabilities TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS chains (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, name TEXT NOT NULL,
  findings TEXT NOT NULL, severity TEXT NOT NULL, description TEXT NOT NULL
);
"""

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def normalize_origin(url: str) -> str:
    """Valida e devolve apenas scheme://host[:port] (sem caminho nem credenciais)."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise ValueError("origem deve usar http:// ou https://")
    if not parts.hostname:
        raise ValueError("origem sem host")
    if parts.username or parts.password:
        raise ValueError("origem não pode conter credenciais")
    if parts.query or parts.fragment:
        raise ValueError("origem não pode conter query ou fragmento")
    port = f":{parts.port}" if parts.port else ""
    host = parts.hostname
    if ":" in host:  # IPv6
        host = f"[{host}]"
    return f"{parts.scheme}://{host}{port}"


@dataclass
class Scope:
    origin: str
    allow_redirects: bool = False
    mutation: bool = False
    max_requests: int = 300
    target: str = ""
    extra_origins: list[str] = field(default_factory=list)

    @property
    def origins(self) -> list[str]:
        out: list[str] = []
        for value in [self.origin, *self.extra_origins]:
            if value not in out:
                out.append(value)
        return out

    def to_json(self) -> dict[str, Any]:
        return {
            "origin": self.origin,
            "target": self.target or self.origin,
            "allow_redirects": self.allow_redirects,
            "mutation": self.mutation,
            "max_requests": self.max_requests,
            "extra_origins": list(self.extra_origins),
        }

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "Scope":
        return cls(
            origin=normalize_origin(raw["origin"]),
            allow_redirects=bool(raw.get("allow_redirects", False)),
            mutation=bool(raw.get("mutation", False)),
            max_requests=int(raw.get("max_requests", 300)),
            target=raw.get("target", raw["origin"]),
            extra_origins=[normalize_origin(item) for item in raw.get("extra_origins", [])],
        )


def init_campaign(
    root: str | Path,
    origin: str,
    *,
    allow_redirects: bool = False,
    mutation: bool = False,
    max_requests: int = 300,
    extra_origins: list[str] | None = None,
) -> Path:
    """Cria a campanha (diretório privado 0700) e grava o escopo uma única vez."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    scope_path = root / "scope.json"
    scope = Scope(
        origin=normalize_origin(origin),
        allow_redirects=allow_redirects,
        mutation=mutation,
        max_requests=int(max_requests),
        extra_origins=[normalize_origin(item) for item in (extra_origins or [])],
    )
    if scope_path.exists():
        raise FileExistsError(f"escopo já existe: {scope_path}")
    scope_path.write_text(json.dumps(scope.to_json(), indent=2) + "\n", encoding="utf-8")
    try:
        scope_path.chmod(0o600)
    except OSError:
        pass
    db = sqlite3.connect(root / "offensive.sqlite3")
    try:
        db.executescript(SCHEMA)
        db.commit()
    finally:
        db.close()
    return root


class Store:
    """Acesso serial ao ledger da campanha."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        scope_path = self.root / "scope.json"
        if not scope_path.exists():
            raise FileNotFoundError(f"campanha sem scope.json: {self.root}")
        self.scope = Scope.from_json(json.loads(scope_path.read_text(encoding="utf-8")))
        # check_same_thread=False: a sonda de race condition despacha em paralelo.
        self.db = sqlite3.connect(self.root / "offensive.sqlite3", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    # ----- requisições (contador no ponto de despacho) -----
    def record_request(
        self, method: str, path: str, status: int, nbytes: int, elapsed_ms: int, note: str = ""
    ) -> int:
        telemetry_path = path.split("?", 1)[0].split("#", 1)[0] or "/"
        with self._lock:
            cur = self.db.execute(
                "INSERT INTO requests(ts, method, path, status, bytes, elapsed_ms, note) VALUES(?,?,?,?,?,?,?)",
                (utc_now(), method.upper(), telemetry_path, int(status), int(nbytes), int(elapsed_ms), note[:200]),
            )
            self.db.commit()
            return int(cur.lastrowid)

    def request_count(self) -> int:
        with self._lock:
            return int(self.db.execute("SELECT COUNT(*) FROM requests").fetchone()[0])

    def list_requests(self) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM requests ORDER BY seq").fetchall()
        return [dict(r) for r in rows]

    def budget_left(self) -> int:
        return max(0, self.scope.max_requests - self.request_count())

    # ----- evidências -----
    def add_evidence(self, kind: str, summary: str, data: dict[str, Any] | None = None) -> str:
        eid = new_id("E")
        self.db.execute(
            "INSERT INTO evidence(id, ts, kind, summary, data) VALUES(?,?,?,?,?)",
            (eid, utc_now(), kind, summary[:500], json.dumps(data or {}, ensure_ascii=False)),
        )
        self.db.commit()
        return eid

    def get_evidence(self, eid: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM evidence WHERE id=?", (eid,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["data"] = json.loads(item["data"] or "{}")
        return item

    def latest_evidence(self, kind: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT * FROM evidence WHERE kind=? ORDER BY ts DESC, rowid DESC LIMIT 1", (kind,)
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["data"] = json.loads(item["data"] or "{}")
        return item

    # ----- candidatos -----
    def add_candidate(
        self,
        klass: str,
        title: str,
        method: str,
        path: str,
        evidence_id: str,
        oracle: str,
        control: str,
        detail: dict[str, Any] | None = None,
        status: str = "candidate",
    ) -> str:
        cid = new_id("C")
        self.db.execute(
            "INSERT INTO candidates(id, ts, klass, title, method, path, evidence_id, status, oracle, control, detail)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                cid,
                utc_now(),
                klass,
                title[:200],
                method.upper(),
                path[:500],
                evidence_id,
                status,
                oracle[:500],
                control[:500],
                json.dumps(detail or {}, ensure_ascii=False),
            ),
        )
        self.db.commit()
        return cid

    def get_candidate(self, cid: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["detail"] = json.loads(item["detail"] or "{}")
        return item

    def candidate_for_finding(self, finding_id: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT * FROM candidates WHERE finding_id=? ORDER BY ts, id LIMIT 1", (finding_id,)
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["detail"] = json.loads(item["detail"] or "{}")
        return item

    def list_candidates(self, klass: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM candidates WHERE 1=1"
        args: list[Any] = []
        if klass:
            sql += " AND klass=?"
            args.append(klass)
        if status:
            sql += " AND status=?"
            args.append(status)
        sql += " ORDER BY ts, id"
        rows = self.db.execute(sql, args).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["detail"] = json.loads(item["detail"] or "{}")
            out.append(item)
        return out

    def update_candidate(self, cid: str, **fields: Any) -> None:
        allowed = {"status", "detail", "oracle", "control", "finding_id", "title"}
        sets, args = [], []
        for key, value in fields.items():
            if key not in allowed:
                raise ValueError(f"campo de candidato inválido: {key}")
            if key == "detail":
                value = json.dumps(value, ensure_ascii=False)
            sets.append(f"{key}=?")
            args.append(value)
        if not sets:
            return
        args.append(cid)
        self.db.execute(f"UPDATE candidates SET {', '.join(sets)} WHERE id=?", args)
        self.db.commit()

    # ----- achados -----
    def add_finding(
        self,
        klass: str,
        title: str,
        severity: str,
        method: str,
        path: str,
        evidence_id: str,
        summary: str,
        capabilities: list[str] | None = None,
    ) -> str:
        fid = new_id("F")
        self.db.execute(
            "INSERT INTO findings(id, ts, klass, title, severity, method, path, evidence_id, summary, capabilities)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                fid,
                utc_now(),
                klass,
                title[:200],
                severity.lower(),
                method.upper(),
                path[:500],
                evidence_id,
                summary[:1000],
                json.dumps(capabilities or [], ensure_ascii=False),
            ),
        )
        self.db.commit()
        return fid

    def list_findings(self) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM findings ORDER BY ts, id").fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["capabilities"] = json.loads(item["capabilities"] or "[]")
            out.append(item)
        return out

    def finding_exists(self, klass: str, path: str) -> bool:
        row = self.db.execute(
            "SELECT 1 FROM findings WHERE klass=? AND path=? LIMIT 1", (klass, path)
        ).fetchone()
        return row is not None

    # ----- cadeias -----
    def add_chain(
        self, name: str, findings: list[str], severity: str, description: str
    ) -> str:
        chid = new_id("CH")
        self.db.execute(
            "INSERT INTO chains(id, ts, name, findings, severity, description) VALUES(?,?,?,?,?,?)",
            (
                chid,
                utc_now(),
                name[:200],
                json.dumps(findings, ensure_ascii=False),
                severity.lower(),
                description[:1000],
            ),
        )
        self.db.commit()
        return chid

    def list_chains(self) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM chains ORDER BY ts, id").fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["findings"] = json.loads(item["findings"] or "[]")
            out.append(item)
        return out

    def clear_chains(self) -> None:
        self.db.execute("DELETE FROM chains")
        self.db.commit()

    # ----- meta -----
    def get_meta(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.db.commit()
