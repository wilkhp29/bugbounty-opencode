"""Adaptadores opcionais para scanners externos (nuclei, httpx, ffuf, dalfox, sqlmap).

Cada `run_*` só executa se o binário existir; o alvo é sempre o `origin` do
escopo. Requisições do scanner externo não são contadas uma a uma — o ledger
registra uma linha EXTERNAL com aviso. No Kali, /usr/bin/httpx pode ser
python3-httpx e não é usado como httpx do ProjectDiscovery.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from typing import Any
from urllib.parse import urlsplit

from .store import Store


def _found(tool: str) -> str | None:
    path = shutil.which(tool)
    if not path:
        return None
    if tool == "httpx" and path == "/usr/bin/httpx":
        return None  # conflito com python3-httpx no Kali
    return path


def _run(cmd: list[str], timeout: int) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.stdout or ""


# ----- nuclei -----
def parse_nuclei_jsonl(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        tid = obj.get("template-id") or obj.get("templateID")
        if not tid:
            continue
        info = obj.get("info") or {}
        out.append({
            "template_id": str(tid),
            "severity": str(info.get("severity", "info")).lower(),
            "name": str(info.get("name", ""))[:120],
            "matched_at": str(obj.get("matched-at") or obj.get("host") or "")[:300],
            "type": str(obj.get("type", ""))[:40],
        })
    return out


def nuclei_command(origin: str, templates: str | None = None) -> list[str]:
    cmd = ["nuclei", "-u", origin, "-jsonl", "-silent", "-nc"]
    if templates:
        cmd += ["-t", templates]
    return cmd


def run_nuclei(store: Store, timeout: int = 180, templates: str | None = None) -> dict[str, Any]:
    if not _found("nuclei"):
        return {"available": False, "findings": 0, "candidates": []}
    proc = subprocess.run(nuclei_command(store.scope.origin, templates), capture_output=True, text=True, timeout=timeout)
    items = parse_nuclei_jsonl(proc.stdout)
    ids: list[str] = []
    for item in items:
        path = urlsplit(item["matched_at"]).path or "/"
        evidence_id = store.add_evidence(
            "nuclei",
            f"nuclei {item['template_id']} ({item['severity']}) em {path}",
            {"template_id": item["template_id"], "severity": item["severity"], "type": item["type"]},
        )
        ids.append(store.add_candidate(
            f"nuclei:{item['template_id']}",
            f"[nuclei] {item['name'] or item['template_id']} ({item['severity']})",
            "GET", path, evidence_id,
            "alert do scanner externo; exige confirmação independente",
            "controle ainda não executado",
            {"template_id": item["template_id"], "matched_at": item["matched_at"]},
        ))
    store.record_request("EXTERNAL", "/", 0, 0, 0, "nuclei (contagem de requisições desconhecida)")
    return {"available": True, "findings": len(items), "candidates": ids, "returncode": proc.returncode,
            "counter_note": "requisições do scanner externo não contadas individualmente"}


# ----- httpx -----
def parse_httpx_jsonl(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        url = obj.get("url")
        if not url:
            continue
        out.append({
            "url": str(url)[:300],
            "status_code": obj.get("status_code"),
            "title": str(obj.get("title") or "")[:120],
            "tech": [str(t)[:40] for t in (obj.get("tech") or [])][:20],
            "webserver": str(obj.get("webserver") or "")[:80],
        })
    return out


def httpx_command(origin: str) -> list[str]:
    return ["httpx", "-u", origin, "-json", "-silent", "-nc"]


def run_httpx(store: Store, timeout: int = 120) -> dict[str, Any]:
    if not _found("httpx"):
        return {"available": False, "items": [],
                "note": "httpx ausente ou /usr/bin/httpx é python3-httpx (conflito Kali)"}
    text = _run(httpx_command(store.scope.origin), timeout)
    items = parse_httpx_jsonl(text)
    store.add_evidence("httpx", f"httpx: {len(items)} resposta(s) de inventário", {"items": items})
    store.record_request("EXTERNAL", "/", 0, 0, 0, "httpx (contagem de requisições desconhecida)")
    return {"available": True, "items": items}


# ----- ffuf -----
_FFUF_RE = re.compile(r"^(.*?)\s+\[Status:\s*(\d+),\s*Size:\s*(\d+)")


def parse_ffuf_stdout(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for line in text.splitlines():
        match = _FFUF_RE.search(line.strip())
        if match:
            out.append({"path": match.group(1)[:200], "status": int(match.group(2)), "size": int(match.group(3))})
    return out


def ffuf_command(origin: str, wordlist: str) -> list[str]:
    return ["ffuf", "-u", origin.rstrip("/") + "/FUZZ", "-w", wordlist,
            "-mc", "200,204,301,302,307,401,403", "-s"]


def run_ffuf(store: Store, wordlist: str, timeout: int = 180) -> dict[str, Any]:
    if not _found("ffuf"):
        return {"available": False, "items": []}
    text = _run(ffuf_command(store.scope.origin, wordlist), timeout)
    items = parse_ffuf_stdout(text)
    store.add_evidence("ffuf", f"ffuf: {len(items)} caminho(s) descoberto(s)", {"items": items[:200]})
    store.record_request("EXTERNAL", "/", 0, 0, 0, "ffuf (contagem de requisições desconhecida)")
    return {"available": True, "items": items}


# ----- dalfox -----
def parse_dalfox_jsonl(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        out.append({
            "type": str(obj.get("type", ""))[:40],
            "poc": str(obj.get("poc") or obj.get("data") or "")[:300],
            "param": str(obj.get("param") or "")[:80],
        })
    return out


def dalfox_command(url: str) -> list[str]:
    return ["dalfox", "url", url, "--format", "json", "--silence"]


def run_dalfox(store: Store, url: str | None = None, timeout: int = 150) -> dict[str, Any]:
    if not _found("dalfox"):
        return {"available": False, "items": []}
    target_url = url or store.scope.origin
    text = _run(dalfox_command(target_url), timeout)
    items = parse_dalfox_jsonl(text)
    store.add_evidence("dalfox", f"dalfox: {len(items)} alerta(s)", {"items": items[:100]})
    store.record_request("EXTERNAL", "/", 0, 0, 0, "dalfox (contagem de requisições desconhecida)")
    return {"available": True, "items": items}


# ----- sqlmap -----
def sqlmap_command(url: str) -> list[str]:
    return ["sqlmap", "-u", url, "--batch", "--smart", "--level", "2", "--risk", "1"]


def parse_sqlmap_stdout(text: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Parameter:"):
            if current:
                out.append(current)
            current = {"parameter": stripped.split(":", 1)[1].strip()[:120]}
        elif stripped.startswith("Type:"):
            current["type"] = stripped.split(":", 1)[1].strip()[:120]
        elif stripped.startswith("Title:"):
            current["title"] = stripped.split(":", 1)[1].strip()[:160]
            out.append(current)
            current = {}
    if current:
        out.append(current)
    return out


def run_sqlmap(store: Store, url: str | None = None, timeout: int = 240) -> dict[str, Any]:
    if not _found("sqlmap"):
        return {"available": False, "items": []}
    target_url = url or store.scope.origin
    text = _run(sqlmap_command(target_url), timeout)
    items = parse_sqlmap_stdout(text)
    store.add_evidence("sqlmap", f"sqlmap: {len(items)} linha(s) de injeção", {"items": items})
    store.record_request("EXTERNAL", "/", 0, 0, 0, "sqlmap (contagem de requisições desconhecida)")
    return {"available": True, "items": items}
