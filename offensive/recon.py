"""Reconhecimento ofensivo automatizado (passivo no alvo, escopo estrito).

Fluxo: GET da raiz, parse de HTML (links, formulários, scripts), coleta de
ativos JS da mesma origem e extração de rotas/parâmetros/sinais. Nenhum
redirecionamento é seguido e nenhum endpoint descoberto é sondado aqui.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urljoin, urlsplit

from .http import OutOfScope, Target
from .store import Store

ROUTE_RE = re.compile(r"""["'`]([^"'`\\\s]{1,160})["'`]""")
SIGNAL_WORDS = {
    "authorization": "authorization",
    "bearer ": "bearer",
    "localstorage": "localStorage",
    "sessionstorage": "sessionStorage",
    "csrf": "csrf",
    "graphql": "graphql",
    "upload": "upload",
    "role": "role",
    "ownerid": "ownerId",
    "token": "token",
    "access_token": "access_token",
    "refresh_token": "refresh_token",
    "jwt": "jwt",
    "admin": "admin",
    "redirect": "redirect",
}
ASSET_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".woff", ".woff2", ".ttf", ".map", ".css")
ALLOWED_PATH = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/_-.~?=&:{}%$")


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.links: list[str] = []
        self.scripts: list[str] = []
        self.forms: list[dict[str, Any]] = []
        self.generator = ""
        self.inline_js: list[str] = []
        self._in_title = False
        self._in_script = False
        self._script_attrs = False
        self._buf: list[str] = []
        self._form: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "link" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"])
            else:
                self._in_script = True
                self._buf = []
        elif tag == "meta" and a.get("name", "").lower() == "generator":
            self.generator = a.get("content", "")
        elif tag == "form":
            self._form = {
                "action": a.get("action", "") or "",
                "method": (a.get("method") or "GET").upper(),
                "inputs": [],
            }
            self.forms.append(self._form)
        elif tag in ("input", "select", "textarea", "button") and self._form is not None:
            name = a.get("name", "")
            if name:
                self._form["inputs"].append(name)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_script:
            self.inline_js.append("".join(self._buf))
            self._in_script = False
        elif tag == "form":
            self._form = None

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_script:
            self._buf.append(data)


def _norm_query_path(path: str) -> tuple[str, list[str], str]:
    """Separa caminho, nomes de parâmetros e um 'sample' com query completa."""
    if "?" not in path:
        return path, [], path
    base, query = path.split("?", 1)
    names: list[str] = []
    for key, _value in parse_qsl(query, keep_blank_values=True):
        if key and key not in names:
            names.append(key)
    return base, names, path


def _route_like(value: str) -> str | None:
    value = value.strip()
    if not value or value.startswith("//") or "://" in value:
        return None
    if not value.startswith("/"):
        if value.startswith(("api/", "rest/", "graphql")):
            value = "/" + value
        else:
            return None
    if not all(ch in ALLOWED_PATH for ch in value):
        return None
    if value in ("/",) or value.lower().endswith(ASSET_EXT):
        return None
    return value[:160]


def _same_origin_path(origin: str, candidate: str) -> str | None:
    try:
        absolute = urljoin(origin.rstrip("/") + "/", candidate)
    except Exception:
        return None
    parts = urlsplit(absolute)
    base = urlsplit(origin)
    if parts.scheme not in ("http", "https") or parts.netloc.lower() != base.netloc.lower():
        return None
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return path


def _merge_endpoint(
    endpoints: dict[str, dict[str, Any]],
    path: str,
    *,
    method: str = "GET",
    source: str = "html",
) -> None:
    base, params, sample = _norm_query_path(path)
    entry = endpoints.setdefault(
        base, {"path": base, "params": [], "sample": sample, "methods": [], "sources": []}
    )
    for p in params:
        if p not in entry["params"]:
            entry["params"].append(p)
    if sample != base and "?" in sample:
        # preserva o sample mais informativo (com valores)
        if entry["sample"] == base or len(sample) > len(entry["sample"]):
            entry["sample"] = sample
    method = method.upper()
    if method not in entry["methods"]:
        entry["methods"].append(method)
    if source not in entry["sources"]:
        entry["sources"].append(source)


def _scan_strings(text: str, origin: str, endpoints: dict[str, dict[str, Any]]) -> None:
    for match in ROUTE_RE.finditer(text):
        route = _route_like(match.group(1))
        if route:
            _merge_endpoint(endpoints, route, method="GET", source="js")


def collect(store: Store, target: Target, max_assets: int = 8) -> dict[str, Any]:
    """Executa o recon e grava evidência + rápido resumo em recon.json."""
    origin = store.scope.origin
    root = target.get("/", note="recon root")
    parser = _PageParser()
    html = root.text if root.status and root.content_type.startswith(("text/html", "application/xhtml")) else ""
    if html:
        try:
            parser.feed(html)
        except Exception:
            pass

    endpoints: dict[str, dict[str, Any]] = {}
    for href in parser.links:
        path = _same_origin_path(origin, href)
        if path:
            _merge_endpoint(endpoints, path, method="GET", source="html")
    forms: list[dict[str, Any]] = []
    for form in parser.forms:
        action = form.get("action") or "/"
        path = _same_origin_path(origin, action) or ("/" if action in ("", "/") else None)
        if not path:
            continue
        base = path.split("?", 1)[0]
        _merge_endpoint(endpoints, path, method=form["method"], source="form")
        for name in form["inputs"]:
            if name not in endpoints[base]["params"]:
                endpoints[base]["params"].append(name)
        forms.append({"action": path, "method": form["method"], "inputs": form["inputs"]})

    # Ativos JS da mesma origem (limitado) para extrair rotas e sinais.
    assets = []
    for src in parser.scripts:
        path = _same_origin_path(origin, src)
        if path and path.split("?", 1)[0].lower().endswith(".js"):
            if path not in assets:
                assets.append(path)
    assets = assets[:max_assets]
    signals: set[str] = set()
    inline_text = "\n".join(parser.inline_js)
    _scan_strings(inline_text, origin, endpoints)
    for key, label in SIGNAL_WORDS.items():
        if key in inline_text.lower() or key in html.lower():
            signals.add(label)

    fetched_assets = []
    for asset in assets:
        resp = target.get(asset, note="recon js")
        if resp.status == 200 and resp.body:
            text = resp.text
            fetched_assets.append({"path": asset, "bytes": len(resp.body)})
            _scan_strings(text, origin, endpoints)
            lower = text.lower()
            for key, label in SIGNAL_WORDS.items():
                if key in lower:
                    signals.add(label)

    tech: list[str] = []
    server = root.header("server")
    powered = root.header("x-powered-by")
    if server:
        tech.append(f"server:{server[:80]}")
    if powered:
        tech.append(f"x-powered-by:{powered[:80]}")
    if parser.generator:
        tech.append(f"generator:{parser.generator[:80]}")

    data = {
        "origin": origin,
        "root_status": root.status,
        "root_bytes": len(root.body),
        "title": " ".join(parser.title.split())[:160],
        "tech": tech,
        "forms": forms,
        "endpoints": sorted(endpoints.values(), key=lambda e: e["path"]),
        "assets": fetched_assets,
        "signals": sorted(signals),
    }
    evidence_id = store.add_evidence(
        "recon",
        f"recon: http {root.status}, {len(endpoints)} endpoints, {len(forms)} formulários, {len(fetched_assets)} assets js",
        data,
    )
    (Path(store.root) / "recon.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"evidence_id": evidence_id, **data}


def load_recon(store: Store) -> dict[str, Any] | None:
    item = store.latest_evidence("recon")
    return item["data"] if item else None


def run(store: Store, target: Target) -> dict[str, Any]:
    return collect(store, target)
