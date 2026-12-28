#!/usr/bin/env python3
"""bb_evidence — Run 12: evidence coupled to the probe at execution time.

A probe is only confirmed when its evidence file existed before the probe
returned and passes the class-specific contract in this module. Evidence is
written to ``<state>/evidence/<probe_id>.json`` with mode 0600.

The contract intentionally contains no secret/token values. It stores
sanitized request/response excerpts plus the specific owner, capability or
state fields that prove the finding.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from bb_rag_bridge import sanitize as rag_sanitize

EVIDENCE_SCHEMA_VERSION = 1
VALID_VERDICTS = {"confirmed", "candidate", "blocked", "unresolved", "fp"}
SUPPORTED_CLASSES = {
    "bola", "mass_assignment", "sensitive_data", "business_logic", "xss",
    "csrf", "clickjacking", "file_disclosure", "input_validation",
    "compose", "race", "anomaly", "generic",
}
REQUIRED_KEYS = (
    "probe_id", "timestamp", "classe", "surface", "actor_alias",
    "request_sanitized", "response_evidence", "control", "identity_proof",
    "impacto", "reproducao", "verdict",
)
SAFE_PROBE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,180}$")
SECRET_KEY_TOKENS = (
    "token", "secret", "cookie", "authorization", "password", "passwd",
    "hash", "apikey", "api_key", "credential", "jwt",
)
SAFE_BODY_KEYS = {
    "role", "isAdmin", "deluxeToken", "quantity", "rating", "ProductId",
    "BasketId", "UserId", "id", "city", "country", "comment", "message",
    "username", "captchaId", "captcha", "email", "price", "Coupon",
}
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
HEX_RE = re.compile(r"\b[a-fA-F0-9]{32,}\b")
BCRYPT_RE = re.compile(r"\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}")


# ---------------------------------------------------------------- sanitize

def _clean_value(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, val in value.items():
            low = str(key).lower()
            if any(tok in low for tok in SECRET_KEY_TOKENS):
                # Preserve presence without the value.
                out[key] = "[REDACTED]" if val not in (None, "", False) else val
            else:
                out[key] = _clean_value(val)
        return out
    if isinstance(value, list):
        return [_clean_value(v) for v in value[:50]]
    if isinstance(value, str):
        text = JWT_RE.sub("[REDACTED_JWT]", value)
        text = BCRYPT_RE.sub("[REDACTED_HASH]", text)
        text = HEX_RE.sub("[REDACTED_HEX]", text)
        text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
        text = rag_sanitize(text)
        # RAG sanitize can be too aggressive for JSON field excerpts; keep it
        # bounded and make sure no raw credential shape survives.
        for pat in (r"(?i)bearer\s+\S+", r"(?i)cookie\s*[:=]\s*\S+",
                    r"(?i)authorization\s*[:=]\s*\S+"):
            text = re.sub(pat, "[REDACTED]", text)
        return text[:2000]
    return value


def sanitize_record(value: Any) -> Any:
    """Recursively sanitize evidence without dropping field structure."""
    if isinstance(value, dict):
        out = {}
        for key, val in value.items():
            low = str(key).lower()
            if str(key) in ("runtime_nonce",):
                out[key] = val
            elif any(tok in low for tok in SECRET_KEY_TOKENS):
                out[key] = "[REDACTED]" if val not in (None, "", False) else val
            else:
                out[key] = sanitize_record(val)
        return out
    if isinstance(value, list):
        return [sanitize_record(v) for v in value[:100]]
    if isinstance(value, str):
        text = JWT_RE.sub("[REDACTED_JWT]", value)
        text = BCRYPT_RE.sub("[REDACTED_HASH]", text)
        text = HEX_RE.sub("[REDACTED_HEX]", text)
        text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
        for pat in (r"(?i)bearer\s+\S+", r"(?i)cookie\s*[:=]\s*\S+",
                    r"(?i)authorization\s*[:=]\s*\S+",
                    r"(?i)(password|passwd|secret|api[_-]?key)\s*[:=]\s*\S+"):
            text = re.sub(pat, "[REDACTED]", text)
        return text[:4000]
    return value


def body_shape(payload: Any) -> dict:
    """Return a sanitized body shape: keys + safe scalar values only."""
    if not isinstance(payload, dict):
        return {"type": type(payload).__name__} if payload is not None else {}
    out = {}
    for key, value in payload.items():
        if str(key).lower() in ("email", "password", "passwordrepeat"):
            out[key] = "[REDACTED]" if value not in (None, "") else value
        elif key in SAFE_BODY_KEYS and isinstance(value, (str, int, float, bool, type(None))):
            out[key] = value if not isinstance(value, str) else value[:160]
        else:
            out[key] = f"<{type(value).__name__}>"
    return out


def request_sanitized(method: str, path: str, data: Any = None,
                      headers: dict | None = None) -> dict:
    return {
        "method": str(method).upper(),
        "path": path,
        "body_shape": body_shape(data),
        "headers_relevant": sanitize_record(headers or {}),
    }


# ---------------------------------------------------------------- persistence

def new_probe_id(run_id: str, classe: str, suffix: str | None = None) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]", "-", f"{run_id}-{classe}")[:120]
    return f"{slug}-{suffix or uuid.uuid4().hex[:10]}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def evidence_dir_for(state_dir: str | Path) -> Path:
    return Path(state_dir) / "evidence"


def persist_evidence(state_dir: str | Path, record: dict) -> dict:
    """Persist one evidence file atomically with chmod 0600."""
    state_dir = Path(state_dir)
    edir = evidence_dir_for(state_dir)
    edir.mkdir(parents=True, exist_ok=True)
    os.chmod(edir, 0o700)
    probe_id = str(record.get("probe_id", ""))
    if not SAFE_PROBE_ID.match(probe_id):
        raise ValueError("unsafe probe_id")
    clean = sanitize_record(record)
    data = (json.dumps(clean, indent=2, sort_keys=True, ensure_ascii=False)
            + "\n").encode("utf-8")
    path = edir / f"{probe_id}.json"
    tmp = edir / f".{probe_id}.{uuid.uuid4().hex[:8]}.tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return {"path": str(path), "relative_path": f"STATE/evidence/{probe_id}.json",
            "sha256": sha256_bytes(data), "bytes": len(data)}


# ---------------------------------------------------------------- validation

def _status(resp: Any) -> int | None:
    if isinstance(resp, dict):
        val = resp.get("status")
        return val if isinstance(val, int) else None
    return None


def _has_value(resp: Any, value: Any) -> bool:
    if value is None:
        return False
    try:
        return str(value) in json.dumps(resp, ensure_ascii=False)
    except (TypeError, ValueError):
        return False


def validate_evidence_record(record: dict) -> dict:
    """Validate schema + class-specific proof requirements.

    Returns {valid, errors, confirmed_ok, confirmed_errors}. ``valid`` means
    the evidence file satisfies the general schema (so candidate/blocked rows
    still have usable evidence). ``confirmed_ok`` is the stricter gate used
    only when a probe asks for ``verdict == confirmed``.
    """
    errors: list[str] = []
    confirmed_errors: list[str] = []
    if not isinstance(record, dict):
        return {"valid": False, "errors": ["not_object"],
                "confirmed_ok": False, "confirmed_errors": ["not_object"]}
    for key in REQUIRED_KEYS:
        if key not in record:
            errors.append(f"missing:{key}")
    pid = record.get("probe_id", "")
    if not isinstance(pid, str) or not SAFE_PROBE_ID.match(pid):
        errors.append("invalid_probe_id")
    if record.get("classe") not in SUPPORTED_CLASSES:
        errors.append("invalid_classe")
    if record.get("verdict") not in VALID_VERDICTS:
        errors.append("invalid_verdict")
    req = record.get("request_sanitized")
    if not isinstance(req, dict) or not all(k in req for k in
                                             ("method", "path", "body_shape",
                                              "headers_relevant")):
        errors.append("invalid_request_sanitized")
    resp = record.get("response_evidence")
    if not isinstance(resp, dict) or "status" not in resp:
        errors.append("invalid_response_evidence")
    control = record.get("control")
    if not isinstance(control, dict) or not all(k in control for k in
                                                 ("request_sanitized",
                                                  "response_evidence",
                                                  "diff_explicito")):
        errors.append("invalid_control")
    ident = record.get("identity_proof")
    if not isinstance(ident, dict) or not all(k in ident for k in
                                               ("endpoint", "response_sanitized",
                                                "campo_que_prova_identidade")):
        errors.append("invalid_identity_proof")
    for key in ("surface", "actor_alias", "impacto", "reproducao",
                "timestamp"):
        if not isinstance(record.get(key), str) or not record.get(key).strip():
            errors.append(f"empty:{key}")
    if not isinstance(resp, dict):
        resp = {}
    if not isinstance(control, dict):
        control = {}

    classe = record.get("classe")
    if classe == "bola":
        paired = (record.get("paired_responses")
                  or resp.get("paired_responses"))
        required_pairs = ("a_on_a", "a_on_b", "b_on_b", "anon_on_b")
        if not isinstance(paired, dict) or not all(
                k in paired for k in required_pairs):
            errors.append("bola:missing_paired_responses")
            confirmed_errors.append("bola:missing_paired_responses")
        else:
            a_on_b = paired.get("a_on_b") or {}
            b_on_b = paired.get("b_on_b") or {}
            a_on_a = paired.get("a_on_a") or {}
            anon_on_b = paired.get("anon_on_b") or {}
            if not _status(a_on_b) or _status(a_on_b) >= 300:
                confirmed_errors.append("bola:a_on_b_not_success")
            if not _status(b_on_b) or _status(b_on_b) >= 300:
                confirmed_errors.append("bola:b_on_b_owner_not_success")
            if not _status(a_on_a) or _status(a_on_a) >= 300:
                confirmed_errors.append("bola:a_on_a_control_not_success")
            if _status(anon_on_b) not in (400, 401, 403, 404):
                confirmed_errors.append("bola:anon_on_b_not_denied")
            owner = (record.get("identity_proof") or {}).get(
                "campo_que_prova_identidade", "")
            if not owner:
                confirmed_errors.append("bola:missing_owner_field")
            owner_marker = record.get("owner_marker")
            if not owner_marker:
                confirmed_errors.append("bola:missing_owner_marker")
            else:
                def _norm(v):
                    return re.sub(r"\s+", "", str(v))

                def _strings(v):
                    if isinstance(v, str):
                        return [v]
                    if isinstance(v, dict):
                        out = []
                        for vv in v.values():
                            out.extend(_strings(vv))
                        return out
                    if isinstance(v, list):
                        out = []
                        for vv in v:
                            out.extend(_strings(vv))
                        return out
                    return [str(v)]

                joined = "".join(_strings(a_on_b))
                if _norm(owner_marker) not in _norm(joined):
                    confirmed_errors.append("bola:owner_marker_absent_in_a_on_b")
            attacker_id = record.get("attacker_id")
            owner_id = record.get("owner_id")
            if attacker_id is None or owner_id is None:
                confirmed_errors.append("bola:missing_actor_or_owner_id")
            elif attacker_id == owner_id:
                confirmed_errors.append("bola:attacker_is_owner")
            if not record.get("impacto", "").strip():
                confirmed_errors.append("bola:missing_impact")
    elif classe == "sensitive_data":
        tri = (record.get("tri_response") or resp.get("tri_response"))
        if not isinstance(tri, dict) or not all(k in tri for k in ("anon", "A", "B")):
            errors.append("sensitive_data:missing_tri_response")
            confirmed_errors.append("sensitive_data:missing_tri_response")
        else:
            if _status(tri.get("anon")) != 401 and _status(tri.get("anon")) != 403:
                # Public or anonymous-readable surface: no auth differential.
                confirmed_errors.append("sensitive_data:anon_not_denied")
            if not any(_status(tri.get(k)) in (200, 201) for k in ("A", "B")):
                confirmed_errors.append("sensitive_data:auth_not_success")
        fields = resp.get("fields_exposed")
        if not fields:
            confirmed_errors.append("sensitive_data:no_specific_field")
    elif classe == "mass_assignment":
        ident = record.get("identity_proof") if isinstance(record.get("identity_proof"), dict) else {}
        if not ident.get("campo_que_prova_identidade"):
            confirmed_errors.append("mass_assignment:missing_identity_field")
        verified = ident.get("verified") or ident.get("role_verified")
        if not verified:
            confirmed_errors.append("mass_assignment:identity_not_verified")
        if not resp.get("admin_capability_verified"):
            confirmed_errors.append("mass_assignment:admin_capability_not_verified")
        if not resp.get("privileged_field"):
            confirmed_errors.append("mass_assignment:missing_privileged_field")
    elif classe == "business_logic":
        normal = resp.get("normal") or (control.get("response_evidence") or {}).get("normal")
        anomalous = resp.get("anomalous") or resp.get("after_state")
        if not normal or not anomalous:
            errors.append("business_logic:missing_normal_or_anomalous")
            confirmed_errors.append("business_logic:missing_normal_or_anomalous")
        elif normal == anomalous:
            confirmed_errors.append("business_logic:no_differential")
        if not resp.get("invariant_violated"):
            confirmed_errors.append("business_logic:invariant_not_identified")
    elif classe == "xss":
        execution = resp.get("execution") or {}
        if not isinstance(execution, dict) or not any(
                execution.get(k) for k in ("dialog", "callback", "dom_marker")):
            confirmed_errors.append("xss:no_observed_execution")
        shot = resp.get("screenshot_path") or record.get("screenshot_path")
        dom = resp.get("dom_path") or record.get("dom_path")
        if not shot:
            confirmed_errors.append("xss:missing_screenshot")
        elif not Path(str(shot)).is_file() or Path(str(shot)).stat().st_size == 0:
            confirmed_errors.append("xss:screenshot_file_missing_or_empty")
        if not dom:
            confirmed_errors.append("xss:missing_dom_snapshot")
        elif not Path(str(dom)).is_file() or Path(str(dom)).stat().st_size == 0:
            confirmed_errors.append("xss:dom_file_missing_or_empty")
        ctrl_exec = ((control.get("response_evidence") or {}).get("execution") or {})
        if any(ctrl_exec.get(k) for k in ("dialog", "callback", "dom_marker")):
            confirmed_errors.append("xss:control_also_executed")
    elif classe == "csrf":
        if not resp.get("cross_origin"):
            confirmed_errors.append("csrf:not_cross_origin")
        if not resp.get("effect_observed"):
            confirmed_errors.append("csrf:no_effect")
        before, after = resp.get("before_state"), resp.get("after_state")
        if before == after or before is None or after is None:
            confirmed_errors.append("csrf:state_unchanged")
        if resp.get("token_validated") is not False or resp.get("origin_validated") is not False:
            confirmed_errors.append("csrf:validation_not_absent")
    elif classe == "clickjacking":
        if not resp.get("framed"):
            confirmed_errors.append("clickjacking:frame_not_rendered")
        if not resp.get("interactive_sensitive_action"):
            confirmed_errors.append("clickjacking:no_sensitive_action")
        if not resp.get("headers_missing"):
            confirmed_errors.append("clickjacking:headers_not_missing")
        if not ((control.get("response_evidence") or {}).get("blocked") is True):
            confirmed_errors.append("clickjacking:negative_control_not_blocked")
    elif classe == "file_disclosure":
        if not resp.get("content_marker"):
            confirmed_errors.append("file_disclosure:no_content_marker")
        if not (_status(resp) == 200):
            confirmed_errors.append("file_disclosure:not_200")
        if _status(control.get("response_evidence")) not in (400, 401, 403, 404):
            confirmed_errors.append("file_disclosure:control_not_denied")
    elif classe == "input_validation":
        if not resp.get("validation_bypassed"):
            confirmed_errors.append("input_validation:validation_not_bypassed")
        if not resp.get("persisted"):
            confirmed_errors.append("input_validation:not_persisted")
    elif classe in ("compose", "race", "anomaly"):
        if not resp and not control:
            confirmed_errors.append(f"{classe}:no_observation")
    return {
        "valid": not errors,
        "errors": errors,
        "confirmed_ok": (not errors and not confirmed_errors),
        "confirmed_errors": confirmed_errors,
    }


def load_evidence(path_or_state: str | Path, probe_id: str | None = None) -> dict | None:
    if probe_id:
        path = evidence_dir_for(path_or_state) / f"{probe_id}.json"
    else:
        path = Path(path_or_state)
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def verify_result_evidence(result: dict, state_dir: str | Path | None = None) -> dict:
    """Verify that a result carries evidence persisted at runtime, unchanged.

    This catches both missing evidence and post-hoc files: the result must
    carry the runtime nonce and persisted timestamp generated while the probe
    was executing, matching the on-disk record and its sha256.
    """
    if not isinstance(result, dict):
        return {"valid": False, "errors": ["not_result"]}
    errors: list[str] = []
    if result.get("evidence_recorded_at_runtime") is not True:
        errors.append("not_recorded_at_runtime")
    if result.get("evidence_verdict_final") != result.get("verdict"):
        errors.append("verdict_not_frozen_with_evidence")
    path_s = result.get("evidence_path")
    if not path_s:
        errors.append("missing_evidence_path")
        path = None
    else:
        path = Path(path_s)
        if state_dir is not None and not path.is_absolute():
            path = Path(state_dir) / path
        if not path.exists():
            errors.append("evidence_file_missing")
    if path and path.exists():
        data = path.read_bytes()
        if result.get("evidence_sha256") != sha256_bytes(data):
            errors.append("evidence_hash_mismatch")
        try:
            rec = json.loads(data)
        except json.JSONDecodeError:
            rec = None
        if not isinstance(rec, dict):
            errors.append("evidence_not_json")
        else:
            if rec.get("probe_id") != result.get("evidence_probe_id"):
                errors.append("probe_id_mismatch")
            if not result.get("evidence_runtime_nonce") or \
                    rec.get("runtime_nonce") != result.get("evidence_runtime_nonce"):
                errors.append("nonce_mismatch")
            if result.get("evidence_persisted_ns") != rec.get("persisted_ns"):
                errors.append("persist_timestamp_mismatch")
            ev = validate_evidence_record(rec)
            if not ev["valid"]:
                errors.extend(f"schema:{e}" for e in ev["errors"])
            if result.get("verdict") == "confirmed" and not ev["confirmed_ok"]:
                errors.extend(f"confirmed:{e}" for e in ev["confirmed_errors"])
    return {"valid": not errors, "errors": errors}


# ---------------------------------------------------------------- recorder

class EvidenceRecorder:
    """Per-probe session. Persists exactly once during the probe call."""

    def __init__(self, evidence_state_dir: str | Path, probe_id: str):
        self.state_dir = Path(evidence_state_dir)
        self.probe_id = probe_id
        self.runtime_nonce = uuid.uuid4().hex
        self.persisted = False
        self.path: str | None = None
        self.sha256: str | None = None
        self.persisted_ns: int | None = None
        self.validation: dict = {"valid": False, "errors": ["not_persisted"],
                                 "confirmed_ok": False,
                                 "confirmed_errors": ["not_persisted"]}
        self.final_verdict: str | None = None

    def persist(self, record: dict, requested_verdict: str) -> str:
        record = dict(record)
        record["probe_id"] = self.probe_id
        record.setdefault("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        record["verdict"] = requested_verdict
        record["runtime_nonce"] = self.runtime_nonce
        record["persisted_ns"] = time.time_ns()
        record["requested_verdict"] = requested_verdict
        validation = validate_evidence_record(record)
        final = requested_verdict
        if final == "confirmed" and not validation["confirmed_ok"]:
            final = "candidate"
            record["verdict"] = final
            record["downgrade_reasons"] = validation["confirmed_errors"]
            validation = validate_evidence_record(record)
        # Even malformed candidate evidence must still be persisted; the
        # general validator result remains visible to the caller/ledger.
        persisted = persist_evidence(self.state_dir, record)
        self.persisted = True
        self.path = persisted["path"]
        self.sha256 = persisted["sha256"]
        self.persisted_ns = record["persisted_ns"]
        self.validation = validation
        self.final_verdict = final
        return final

    def metadata(self, result: dict, expose_verdict: bool = True) -> dict:
        """Attach runtime proof fields after persistence (or fail closed)."""
        out = dict(result)
        requested = out.get("verdict")
        if not self.persisted:
            final = "candidate" if requested == "confirmed" else requested
            if expose_verdict and requested is not None:
                out["verdict"] = final
            out.update({
                "evidence_recorded_at_runtime": False,
                "evidence_path": None,
                "evidence_sha256": None,
                "evidence_probe_id": self.probe_id,
                "evidence_runtime_nonce": self.runtime_nonce,
                "evidence_persisted_ns": None,
                "evidence_verdict_final": final,
                "evidence_validation": {"valid": False,
                                        "errors": ["not_persisted_at_runtime"],
                                        "confirmed_ok": False,
                                        "confirmed_errors": ["not_persisted_at_runtime"]},
                "evidence_downgraded": requested == "confirmed",
            })
            return out
        out.update({
            "evidence_recorded_at_runtime": True,
            "evidence_path": self.path,
            "evidence_sha256": self.sha256,
            "evidence_probe_id": self.probe_id,
            "evidence_runtime_nonce": self.runtime_nonce,
            "evidence_persisted_ns": self.persisted_ns,
            "evidence_verdict_final": self.final_verdict,
            "evidence_validation": self.validation,
            "evidence_downgraded": requested == "confirmed" and self.final_verdict != "confirmed",
        })
        if expose_verdict and requested is not None and self.final_verdict is not None:
            out["verdict"] = self.final_verdict
        return out


# ---------------------------------------------------------------- reconcile

def reclassify_without_evidence(findings: list[dict],
                                state_dir: str | Path | None = None) -> list[dict]:
    """Return findings with any confirmed row lacking runtime evidence demoted."""
    out = []
    for finding in findings:
        row = dict(finding)
        if row.get("verdict") == "confirmed":
            result = {
                "verdict": "confirmed",
                "evidence_recorded_at_runtime": row.get("evidence_recorded_at_runtime"),
                "evidence_verdict_final": row.get("evidence_verdict_final"),
                "evidence_path": row.get("evidence_path"),
                "evidence_sha256": row.get("evidence_sha256"),
                "evidence_probe_id": row.get("evidence_probe_id"),
                "evidence_runtime_nonce": row.get("evidence_runtime_nonce"),
                "evidence_persisted_ns": row.get("evidence_persisted_ns"),
            }
            check = verify_result_evidence(result, state_dir)
            if not check["valid"]:
                row["requested_verdict"] = "confirmed"
                row["verdict"] = "candidate"
                row["evidence_reclassification"] = {
                    "reason": "confirmed_without_runtime_evidence",
                    "errors": check["errors"],
                }
        out.append(row)
    return out


# ---------------------------------------------------------------- test objects

def write_test_objects(path: str | Path, objects: list[dict],
                       run_id: str | None = None) -> dict:
    """Write/merge test-owned object metadata with chmod 0600."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if path.exists():
        try:
            existing = json.loads(path.read_text())
            if isinstance(existing, dict):
                rows = existing.get("objects", [])
            elif isinstance(existing, list):
                rows = existing
        except (json.JSONDecodeError, OSError):
            rows = []
    known = {(r.get("run_id"), r.get("object_type"), r.get("id")) for r in rows}
    for obj in objects:
        row = dict(obj)
        if run_id and not row.get("run_id"):
            row["run_id"] = run_id
        row.setdefault("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                  time.gmtime()))
        row.setdefault("test_owned", True)
        key = (row.get("run_id"), row.get("object_type"), row.get("id"))
        if key not in known:
            rows.append(row)
            known.add(key)
    payload = {"schema": 1, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                         time.gmtime()),
               "objects": rows}
    tmp = path.with_suffix(path.suffix + f".{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(sanitize_record(payload), indent=2))
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return payload


def load_test_objects(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            return data.get("objects", [])
        if isinstance(data, list):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return []
