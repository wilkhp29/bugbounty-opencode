"""Active Directory / Kerberos: NTLM type-2 (info disclosure) e enumeração de usuários AS-REQ.

O AS-REQ é construído em DER mínimo (python stdlib) e enviado por UDP ao KDC;
a resposta KRB-ERROR distingue principal desconhecido (6) de pré-autenticação
exigida (25). Falhas de rede viram `exists: null`, nunca um negativo.
"""
from __future__ import annotations

import base64
import os
import socket
import struct
from typing import Any

from .http import Target
from .store import Store

# ----- NTLM -----
NTLM_FLAGS = 0x00888205


def build_type2_message(
    *,
    target_name: str = "DANYLAB",
    netbios: str = "DANYLAB",
    dns_domain: str = "danylab.invalid",
    dns_computer: str = "dc01.danylab.invalid",
    challenge: bytes = b"DANYLAB!",
) -> bytes:
    """Monta um NTLMSSP type 2 sintético válido para testes e laboratório."""
    tn = target_name.encode("utf-16le")
    pairs = [(2, netbios.encode("utf-16le")), (1, "DC01".encode("utf-16le")),
             (4, dns_domain.encode("utf-16le")), (3, dns_computer.encode("utf-16le"))]
    info = b"".join(struct.pack("<HH", av_id, len(value)) + value for av_id, value in pairs) + struct.pack("<HH", 0, 0)
    challenge = challenge[:8].ljust(8, b"\x00")
    header = (
        b"NTLMSSP\x00"
        + struct.pack("<I", 2)
        + struct.pack("<HHI", len(tn), len(tn), 48)
        + struct.pack("<I", NTLM_FLAGS)
        + challenge
        + b"\x00" * 8
        + struct.pack("<HHI", len(info), len(info), 48 + len(tn))
    )
    return header + tn + info


def parse_ntlm_type2(token_bytes: bytes) -> dict[str, Any]:
    """Extrai domínio/computer/av pairs de uma mensagem NTLMSSP type 2."""
    raw = token_bytes
    if raw[:8] != b"NTLMSSP\x00":
        raise ValueError("não é NTLMSSP")
    if struct.unpack_from("<I", raw, 8)[0] != 2:
        raise ValueError("não é NTLM type 2")
    flags = struct.unpack_from("<I", raw, 20)[0]
    challenge = raw[24:32]

    def secbuf(offset: int) -> bytes:
        length, _maxlen, sec = struct.unpack_from("<HHI", raw, offset)
        return raw[sec:sec + length] if sec + length <= len(raw) else b""

    target_name = secbuf(12).decode("utf-16le", "replace")
    out: dict[str, Any] = {
        "flags": f"0x{flags:08x}",
        "challenge": challenge.hex(),
        "target_name": target_name,
        "netbios_domain": None,
        "netbios_computer": None,
        "dns_domain": None,
        "dns_computer": None,
    }
    info = secbuf(40)
    i = 0
    while i + 4 <= len(info):
        av_id, av_len = struct.unpack_from("<HH", info, i)
        i += 4
        if av_id == 0:
            break
        value = info[i:i + av_len]
        i += av_len
        if av_id == 2:
            out["netbios_domain"] = value.decode("utf-16le", "replace")
        elif av_id == 1:
            out["netbios_computer"] = value.decode("utf-16le", "replace")
        elif av_id == 4:
            out["dns_domain"] = value.decode("utf-16le", "replace")
        elif av_id == 3:
            out["dns_computer"] = value.decode("utf-16le", "replace")
    return out


def _ntlm_token_from_header(header_value: str) -> bytes | None:
    if not header_value:
        return None
    for part in header_value.split(","):
        part = part.strip()
        if part.upper().startswith("NTLM "):
            token = part.split(None, 1)[1].strip()
            try:
                return base64.b64decode(token, validate=False)
            except Exception:
                return None
    return None


def check_ntlm(store: Store, target: Target, path: str = "/") -> list[str]:
    """Detecta WWW-Authenticate: NTLM type 2 e cria candidato com o info leak do domínio."""
    resp = target.get(path, note="ad ntlm probe")
    raw = _ntlm_token_from_header(resp.header("www-authenticate"))
    if not raw:
        return []
    try:
        info = parse_ntlm_type2(raw)
    except Exception:
        return []
    evidence_id = store.add_evidence(
        "ntlm_info",
        f"WWW-Authenticate NTLM type 2 em {path}: domínio={info['dns_domain']} computer={info['dns_computer']}",
        info,
    )
    detail = {"path": path, **info}
    return [store.add_candidate(
        "ntlm_info",
        f"NTLM type 2 revela domínio/host interno em {path}",
        "GET",
        path,
        evidence_id,
        f"cabeçalho NTLM type 2: dns_domain={info['dns_domain']} dns_computer={info['dns_computer']}",
        "resposta sem WWW-Authenticate NTLM",
        detail,
    )]


# ----- Kerberos (DER mínimo) -----
def _der_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(raw)]) + raw


def _tlv(tag: int, content: bytes) -> bytes:
    return bytes([tag]) + _der_len(len(content)) + content


def _int_der(value: int) -> bytes:
    if value == 0:
        return b"\x02\x01\x00"
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    if raw[0] & 0x80:
        raw = b"\x00" + raw
    return _tlv(0x02, raw)


def _ctx(number: int, inner: bytes) -> bytes:
    return _tlv(0xA0 | number, inner)


def _general_string(text: str) -> bytes:
    return _tlv(0x1B, text.encode("utf-8"))


def _kerberos_time(text: str = "20300101000000Z") -> bytes:
    return _tlv(0x18, text.encode("ascii"))


def _principal_name(name: str, name_type: int = 1, extra: list[str] | None = None) -> bytes:
    strings = [name] + (extra or [])
    seq = b"".join(_general_string(item) for item in strings)
    return _tlv(0x30, _ctx(0, _int_der(name_type)) + _ctx(1, _tlv(0x30, seq)))


def build_as_req(username: str, realm: str, nonce: int | None = None, upto: str = "20300101000000Z") -> bytes:
    """AS-REQ (APPLICATION 10) sem padata — permite distinguir existência de usuário."""
    nonce = nonce if nonce is not None else (int.from_bytes(os.urandom(4), "big") & 0x7FFFFFFF) or 1
    kdc_options = _tlv(0x03, b"\x00" + (0x40810010).to_bytes(4, "big"))
    body = (
        _ctx(0, kdc_options)
        + _ctx(1, _principal_name(username, 1))
        + _ctx(2, _general_string(realm))
        + _ctx(3, _principal_name("krbtgt", 2, [realm]))
        + _ctx(5, _kerberos_time(upto))
        + _ctx(7, _int_der(nonce))
    )
    req_body = _tlv(0x30, body)
    kdc_req = _tlv(0x30, _ctx(1, _int_der(5)) + _ctx(2, _int_der(10)) + _ctx(4, req_body))
    return _tlv(0x6A, kdc_req)


def _read_tlv(data: bytes, offset: int) -> tuple[int, bytes, int]:
    tag = data[offset]
    i = offset + 1
    length = data[i]
    i += 1
    if length & 0x80:
        size = length & 0x7F
        length = int.from_bytes(data[i:i + size], "big")
        i += size
    end = i + length
    if end > len(data):
        raise ValueError("TLV truncado")
    return tag, data[i:end], end


def _walk(data: bytes):
    i = 0
    while i < len(data):
        try:
            tag, content, nxt = _read_tlv(data, i)
        except Exception:
            return
        yield tag, content
        if tag & 0x20:  # construído
            yield from _walk(content)
        i = nxt


def parse_krb_error(data: bytes) -> dict[str, Any] | None:
    """Devolve {'kind': 'KRB-ERROR', 'error_code': n} ou {'kind': 'AS-REP'}."""
    if not data:
        return None
    for tag, content in _walk(data):
        if tag == 0xA6:  # [6] error-code explícito
            try:
                inner_tag, inner_content, _ = _read_tlv(content, 0)
                if inner_tag == 0x02:
                    return {"kind": "KRB-ERROR", "error_code": int.from_bytes(inner_content, "big")}
            except Exception:
                pass
        if tag == 0x86:  # [6] implícito
            return {"kind": "KRB-ERROR", "error_code": int.from_bytes(content, "big")}
    if data[0] in (0x6B, 0x6C):  # APPLICATION 11/12 (AS-REP/TGS-REP)
        return {"kind": "AS-REP", "error_code": None}
    return None


def classify_user_exists(error_code: int | None, kind: str | None) -> bool | None:
    if kind == "AS-REP":
        return True
    if error_code == 25:  # KDC_ERR_PREAUTH_REQUIRED
        return True
    if error_code in (6, 32):  # KDC_ERR_C_PRINCIPAL_UNKNOWN / KDC_ERR_CLIENT_NOT_TRUSTED-ish
        return False if error_code == 6 else None
    return None


def kerberos_user_enum(
    kdc: str, realm: str, usernames: list[str], *, timeout: float = 1.5, port: int = 88
) -> list[dict[str, Any]]:
    """Enumera usuários por AS-REQ sem credenciais (UDP)."""
    results: list[dict[str, Any]] = []
    for user in usernames:
        entry: dict[str, Any] = {"user": user, "exists": None, "error_code": None, "kind": None, "error": None}
        try:
            addr_info = socket.getaddrinfo(kdc, port, type=socket.SOCK_DGRAM)
            family, _socktype, _proto, _canon, sockaddr = addr_info[0]
            with socket.socket(family, socket.SOCK_DGRAM) as sock:
                sock.settimeout(timeout)
                sock.sendto(build_as_req(user, realm), sockaddr)
                data, _ = sock.recvfrom(4096)
            parsed = parse_krb_error(data)
            if parsed:
                entry["kind"] = parsed.get("kind")
                entry["error_code"] = parsed.get("error_code")
                entry["exists"] = classify_user_exists(entry["error_code"], entry["kind"])
        except Exception as exc:
            entry["error"] = type(exc).__name__
        results.append(entry)
    return results
