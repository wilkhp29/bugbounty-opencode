#!/usr/bin/env python3
"""bb_finding — Run 10: differential finding logic.

Replaces the generic "200 + body > 50 bytes" criterion. A finding is
CONFIRMED only when the probe's positive condition holds AND a negative
control behaves differently, with a validated identity and demonstrated
impact. Public-by-design surfaces (no differential observable) classify
as candidate, never confirmed.

Verdicts: confirmed | candidate | blocked | unresolved | fp
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

VALID_VERDICTS = {"confirmed", "candidate", "blocked", "unresolved", "fp"}


@dataclass
class DifferentialProbe:
    """One probe kind with its positive condition, negative control,
    identity, impact and sanitized reproduction."""
    kind: str                      # bola | mass_assignment | business_logic | xss | sensitive_data | anomaly | compose | race
    route: str
    method: str
    identity: str                  # A | B | anon
    oracle_pos: str                # class-specific positive condition
    oracle_neg: str                # same operation without the condition
    impacto: str                   # what changed / was accessed
    reproducao: str                # sanitized minimal reproduction
    pos_status: int | None = None
    neg_status: int | None = None
    pos_evidence: str = ""
    neg_evidence: str = ""


def _ok(status: int | None) -> bool:
    return status is not None and 200 <= status < 300


def _denied(status: int | None) -> bool:
    return status is not None and status in (400, 401, 403, 404)


def confirm_differential(probe: DifferentialProbe) -> dict:
    """Classify one probe. Returns {verdict, oracle_pos, oracle_neg,
    identidade, impacto, reproducao, evidence}.

    Rules per kind (public-by-design surfaces with no differential
    observable classify as candidate, never confirmed):

      bola:            pos=200 with owner data; neg=400/401/403/404 for
                       non-owner -> confirmed. pos==neg -> candidate.
      mass_assignment: pos=201 with privileged field reflected; neg=base
                       registration without the field shows default ->
                       confirmed. Same role both ways -> candidate.
      business_logic:  pos=2xx with boundary value persisted/accepted;
                       neg=control with normal value behaves identically
                       (no differential) -> candidate; rejection of both
                       -> candidate (input validated).
      xss:             pos=payload present unencoded in sink/DOM;
                       neg=control payload encoded/absent -> confirmed;
                       both encoded -> candidate.
      sensitive_data:  pos=authenticated 200 with data beyond anon;
                       neg=anon 401/403 -> confirmed only if the exposed
                       data is non-public (differential observable);
                       anon==auth -> candidate (public by design).
      anomaly:         pos=deviation from endpoint baseline;
                       neg=baseline stable -> confirmed as anomaly signal
                       (candidate for vulnerability until oracle proven).
      compose:         pos=composed hypothesis probe shows cross-effect;
                       neg=each surface independent -> candidate.
      race:            pos=multiple concurrent single-use ops accepted;
                       neg=sequential single-use -> confirmed; else
                       candidate.
    """
    kind = probe.kind
    verdict = "unresolved"
    if probe.neg_status is None:
        # No negative control observed yet: 2xx -> candidate, denied ->
        # blocked, anything else -> unresolved. Never confirmed without a
        # control. Run 11: evidence-only kinds (anomaly/compose/race/xss)
        # with a pos_evidence but no control are candidate, not unresolved.
        if _ok(probe.pos_status):
            verdict = "candidate"
        elif _denied(probe.pos_status):
            verdict = "blocked"
        elif probe.pos_evidence:
            verdict = "candidate"
        else:
            verdict = "unresolved"
    elif kind == "bola":
        if _ok(probe.pos_status) and _denied(probe.neg_status):
            verdict = "confirmed"
        elif _ok(probe.pos_status) and probe.pos_status == probe.neg_status:
            verdict = "candidate"
        elif _denied(probe.pos_status):
            verdict = "blocked"
    elif kind == "mass_assignment":
        # Run 11 FASE 1e: status difference alone is insufficient. The
        # response/evidence must show a privileged role/capability change,
        # and the identity must be recorded. Read-only capability proof is
        # represented by explicit evidence (whoami/profile/admin marker).
        privileged_words = ("role=admin", "role:admin", "isadmin", "deluxetoken",
                            "admin capability", "whoami admin", "privilege")
        evidence_text = (probe.pos_evidence + " " + probe.oracle_pos + " "
                         + probe.impacto).lower().replace(" ", "")
        has_privilege_proof = any(w.replace(" ", "") in evidence_text
                                  for w in privileged_words)
        has_identity = probe.identity in ("A", "B")
        if (_ok(probe.pos_status) and probe.pos_status != probe.neg_status
                and has_privilege_proof and has_identity):
            verdict = "confirmed"
        elif _ok(probe.pos_status):
            verdict = "candidate"
        else:
            verdict = "blocked"
    elif kind == "business_logic":
        # Run 11 FASE 1c: confirm only with an explicit violated invariant
        # (balance/coupon/quantity/discount) AND paired reproduction
        # (normal vs anomalous). Generic "2xx accepted" is candidate.
        invariant_words = ("balance", "coupon", "quantity", "discount",
                           "price", "negative", "total", "wallet")
        has_invariant = any(w in (probe.oracle_pos + probe.impacto).lower()
                            for w in invariant_words)
        paired = bool(probe.pos_evidence and probe.neg_evidence
                      and probe.pos_evidence != probe.neg_evidence)
        if _ok(probe.pos_status) and _ok(probe.neg_status) and has_invariant \
                and paired:
            verdict = "confirmed"
        elif _ok(probe.pos_status) and _ok(probe.neg_status):
            verdict = "candidate"  # both accepted: no differential yet
        elif _ok(probe.pos_status) and not _ok(probe.neg_status):
            verdict = "confirmed" if has_invariant else "candidate"
        elif not _ok(probe.pos_status) and _ok(probe.neg_status):
            verdict = "confirmed"  # boundary rejected, normal accepted
        else:
            verdict = "candidate"
    elif kind == "xss":
        if probe.pos_evidence and probe.neg_evidence and \
                probe.pos_evidence != probe.neg_evidence:
            verdict = "confirmed"
        elif probe.pos_evidence:
            verdict = "candidate"
        else:
            verdict = "unresolved"
    elif kind == "sensitive_data":
        # Run 11 FASE 1a: confirm only if A accesses data B/anon did not
        # publicly expose. Public-by-design (anon==auth 200) -> candidate.
        public_words = ("public", "catalog", "by design", "intentionally")
        oracle_says_public = any(w in (probe.oracle_pos + probe.oracle_neg
                                       ).lower() for w in public_words)
        if oracle_says_public:
            # Public-by-design surface: never confirmed, always candidate.
            verdict = "candidate"
        elif _ok(probe.pos_status) and _denied(probe.neg_status):
            verdict = "confirmed"
        elif _ok(probe.pos_status) and probe.pos_status == probe.neg_status:
            verdict = "candidate"
        elif _denied(probe.pos_status):
            verdict = "blocked"
        else:
            verdict = "unresolved"
    elif kind == "anomaly":
        # Run 11: confirm only with a real negative control (non-empty,
        # different from pos). Empty neg_evidence is not a valid control.
        if probe.pos_evidence and probe.neg_evidence and \
                probe.pos_evidence != probe.neg_evidence:
            verdict = "confirmed"
        elif probe.pos_evidence:
            verdict = "candidate"
        else:
            verdict = "unresolved"
    elif kind == "compose":
        # Run 11 FASE 1b: confirm only with an observable cross-effect
        # (field reflected + route rendering in a different context =
        # stored XSS with identified sink). Generic "two benign obs" ->
        # candidate.
        sink_words = ("sink", "reflect", "render", "stored", "dom",
                      "innerHTML", "eval", "document.write")
        has_sink = any(w in (probe.oracle_pos + probe.impacto).lower()
                       for w in sink_words)
        observable = bool(probe.pos_evidence and probe.neg_evidence
                          and probe.pos_evidence != probe.neg_evidence)
        if observable and has_sink:
            verdict = "confirmed"
        elif observable:
            verdict = "candidate"  # cross-effect but no identified sink
        elif probe.pos_evidence:
            verdict = "candidate"
        else:
            verdict = "unresolved"
    elif kind == "race":
        if probe.pos_evidence and probe.neg_evidence and \
                probe.pos_evidence != probe.neg_evidence:
            verdict = "confirmed"
        elif probe.pos_evidence:
            verdict = "candidate"
        else:
            verdict = "unresolved"
    assert verdict in VALID_VERDICTS
    return {
        "verdict": verdict,
        "kind": kind,
        "route": probe.route,
        "method": probe.method,
        "oracle_pos": probe.oracle_pos,
        "oracle_neg": probe.oracle_neg,
        "identidade": probe.identity,
        "impacto": probe.impacto,
        "reproducao": probe.reproducao,
        "pos_status": probe.pos_status,
        "neg_status": probe.neg_status,
        "evidence": {"pos": probe.pos_evidence[:300],
                     "neg": probe.neg_evidence[:300]},
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def reclassify_run10_provisionals(findings: list[dict]) -> dict:
    """Reclassify the Run 8/9 '18 provisionals' under the new criterion.

    Generic-200 findings have no control/differential evidence: they are
    candidates (or NA when public-by-design), never confirmed.
    """
    out = {"confirmed": 0, "candidate": 0, "blocked": 0,
           "unresolved": 0, "fp": 0, "details": []}
    for f in findings:
        verdict = "candidate"  # no differential evidence recorded
        out[verdict] += 1
        out["details"].append({
            "id": f.get("id"), "route": f.get("route"),
            "old_status": "provisional_accepted_by_agent",
            "new_verdict": verdict,
            "reason": "generic 200+body criterion; no oracle/control evidence",
        })
    return out


# ---------------------------------------------------------------- semantic

# Public-by-design surface tokens (derived from observation: catalog/hint/
# challenge/quantity/security-question/memory endpoints are intentionally
# public in a shop-style app; NOT from prior Juice Shop knowledge).
PUBLIC_BY_DESIGN_TOKENS = (
    "product", "catalog", "hint", "challenge", "quantity", "recycle",
    "securityquestion", "security_question", "memory", "memories",
    "delivery", "complaint", "captcha", "feedback",
)

# Routes whose data is intentionally public for any visitor.
PUBLIC_BY_DESIGN_ROUTES = {
    "/api/Products", "/api/Hints", "/api/Challenges", "/api/Quantitys",
    "/api/SecurityQuestions", "/api/Recycles", "/api/Deliverys",
    "/api/Complaints", "/rest/memories", "/rest/image-captcha",
    "/rest/public-queue", "/rest/country-mapping",
}


def classify_semantic(finding: dict) -> dict:
    """Semantic review of one confirmed/structural finding.

    Returns {semantic_verdict, reason, impact_explicit}. Categories:
      real_vulnerability — a principal/object that should NOT have access
        has it (BOLA/IDOR/BAC via A/B/anon differential), OR an effect the
        app does not otherwise allow (balance/coupon/role), OR another
        owner's data exposed.
      public_by_design — catalog/hints/challenges/quantitys/
        security_questions/memories public endpoints; data intentionally
        public (not a vuln).
      oracle_too_weak — structural criterion passed but no demonstrated
        impact / no valid control.
    """
    route = finding.get("route", "")
    oracle_pos = (finding.get("oracle_pos") or "").lower()
    oracle_neg = (finding.get("oracle_neg") or "").lower()
    impacto = finding.get("impacto") or ""
    reproducao = finding.get("reproducao") or ""
    identity = finding.get("identidade_valida") or finding.get("identidade") or ""

    # public_by_design: route in the public set OR oracle mentions a
    # public surface with no differential observable.
    route_public = route in PUBLIC_BY_DESIGN_ROUTES
    token_public = any(tok in route.lower() for tok in PUBLIC_BY_DESIGN_TOKENS)
    oracle_says_public = ("public" in oracle_pos or "catalog" in oracle_pos
                          or "by design" in oracle_pos)

    # Strict semantic bar: generic labels like "cross-user", "role",
    # "duplicate" or "concurrent" are not evidence by themselves. Require
    # persisted paired status/body evidence with owner/capability/state
    # details. Legacy Run 10 records did not persist differential evidence;
    # those must remain oracle_too_weak rather than be upgraded by labels.
    diff = finding.get("differential") or {}
    diff_evidence = diff.get("evidence") or {}
    pos_ev = str(diff_evidence.get("pos", "")).lower()
    neg_ev = str(diff_evidence.get("neg", "")).lower()
    pos_status, neg_status = diff.get("pos_status"), diff.get("neg_status")
    paired_control = (pos_status is not None and neg_status is not None
                      and pos_status != neg_status and bool(pos_ev) and bool(neg_ev))
    explicit_owner_proof = (paired_control and
                            ("userid=" in pos_ev or "ownerid=" in pos_ev
                             or ("owner" in pos_ev and "user" in pos_ev)))
    explicit_capability_proof = (paired_control and
                                 ("role=admin" in pos_ev or "deluxetoken=true" in pos_ev
                                  or "admin capability" in pos_ev)
                                 and finding.get("identity_proof") is True)
    if explicit_capability_proof:
        has_differential = True
    explicit_state_proof = (paired_control and
                            ("count=" in pos_ev or "balance=" in pos_ev
                             or "coupon applied" in pos_ev or "before=" in pos_ev))
    # Run 12: runtime-persisted, hash-verified probe evidence satisfies the
    # differential bar only for the exact class-specific proof contract
    # already validated by bb_evidence (paired owner marker for BOLA,
    # cross-origin state effect for CSRF, non-public fields for sensitive
    # data). Legacy label-only records never carry these flags.
    ev_val = finding.get("evidence_validation") or {}
    ev_ver = finding.get("evidence_verified") or {}
    runtime_evidence_ok = (
        finding.get("evidence_recorded_at_runtime") is True
        and ev_val.get("confirmed_ok") is True
        and ev_ver.get("valid") is True)
    runtime_owner_proof = bool(
        runtime_evidence_ok and finding.get("evidence_class") == "bola"
        and finding.get("identity_proof") is True
        and pos_status in (200, 201)
        and neg_status in (400, 401, 403, 404)
        and (finding.get("impacto") or "").strip() not in ("", "unrecorded"))
    runtime_state_proof = bool(
        runtime_evidence_ok and finding.get("evidence_class") == "csrf")
    route_is_public = route_public or token_public
    runtime_sensitive_proof = bool(
        runtime_evidence_ok and finding.get("evidence_class") == "sensitive_data"
        and not route_is_public)
    has_differential = (explicit_owner_proof or explicit_capability_proof
                        or explicit_state_proof or runtime_owner_proof
                        or runtime_state_proof or runtime_sensitive_proof)
    has_identity = bool(identity and identity not in ("unrecorded", ""))
    has_impact = bool(impacto and impacto not in ("unrecorded", ""))
    has_reproduction = bool(reproducao and "gate" not in reproducao)

    # oracle_too_weak: structural pass but no demonstrable effect.
    weak_oracle = ("mutation on one surface" in oracle_pos
                   or "responds 200 with data" in oracle_pos
                   or "200 with user/admin data" in oracle_pos
                   and not has_differential)

    if (route_public or token_public or oracle_says_public) and not has_differential:
        semantic = "public_by_design"
        reason = (f"route {route} is a public-by-design surface "
                  f"(catalog/hint/challenge/quantity/public-data endpoint)")
    elif has_differential and has_identity and has_impact and has_reproduction:
        semantic = "real_vulnerability"
        reason = (f"differential identity ({identity}) + explicit impact "
                  f"('{impacto[:40]}') + reproduction")
    elif weak_oracle or not has_impact:
        semantic = "oracle_too_weak"
        reason = ("structural criterion passed but oracle is generic "
                  "('200 with data' / 'mutation readable') with no "
                  "demonstrated effect")
    else:
        semantic = "oracle_too_weak"
        reason = "no differential signal beyond status code"

    return {
        "semantic_verdict": semantic,
        "reason": reason,
        "impact_explicit": has_impact,
        "identity_validated": has_identity,
        "reproduction_present": has_reproduction,
    }


def semantic_recount(findings: list[dict]) -> dict:
    """Recount confirmed findings by semantic verdict.

    Returns {real_confirmados, structural_confirmed, candidates,
    public_by_design, oracle_too_weak, precisao_semantica}.
    """
    out = {"real_confirmados": 0, "structural_confirmed": len(findings),
           "candidates": 0, "public_by_design": 0, "oracle_too_weak": 0,
           "details": []}
    for f in findings:
        sem = classify_semantic(f)
        v = sem["semantic_verdict"]
        if v == "real_vulnerability":
            out["real_confirmados"] += 1
        elif v == "public_by_design":
            out["public_by_design"] += 1
        elif v == "oracle_too_weak":
            out["oracle_too_weak"] += 1
        out["details"].append({
            "id": f.get("id"), "route": f.get("route"),
            "structural_verdict": f.get("verdict", "confirmed"),
            "semantic_verdict": v, "reason": sem["reason"],
        })
    sc = out["structural_confirmed"]
    out["precisao_semantica"] = (round(out["real_confirmados"] / sc, 4)
                                 if sc else 0.0)
    return out
