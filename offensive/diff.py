"""Normalização de texto e comparação por diferencial. Puro: sem rede."""

from __future__ import annotations

import hashlib
import html
import re
import urllib.parse

_WS = re.compile(r"\s+")

def normalize(text: str) -> str:
    if text is None:
        return ""
    prev = None
    cur = text
    while prev != cur:
        prev = cur
        cur = urllib.parse.unquote(cur)
    cur = html.unescape(cur)
    cur = cur.casefold()
    cur = _WS.sub(" ", cur)
    return cur

def compare(baseline: str, response: str, payload: str = "") -> dict:
    base_n = normalize(baseline)
    resp_n = normalize(response)
    pay_n = normalize(payload) if payload else ""
    reflected = bool(pay_n) and pay_n in resp_n and (not pay_n or pay_n not in base_n)
    return {
        "status_changed": None,  # preenchido pela camada HTTP
        "reflected_payload": reflected,
        "body_changed": base_n != resp_n,
        "len_ratio": round(len(resp_n) / max(len(base_n), 1), 3),
        "body_hash": hashlib.sha256(resp_n.encode()).hexdigest()[:16],
    }
