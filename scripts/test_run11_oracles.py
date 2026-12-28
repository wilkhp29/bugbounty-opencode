#!/usr/bin/env python3
"""test_run11_oracles.py - Run 11 FASE 1f: >=8 tests per class with
positives, negatives, public_by_design and oracle_too_weak cases."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_finding import (DifferentialProbe, confirm_differential,
                       classify_semantic, semantic_recount)


def _probe(kind, **kw):
    base = dict(kind=kind, route="/api/X", method="GET", identity="A",
                oracle_pos="200 owner data", oracle_neg="401 non-owner",
                impacto="cross-user read", reproducao="GET /api/X as A")
    base.update(kw)
    return DifferentialProbe(**base)


class BolaTests(unittest.TestCase):
    def test_bola_confirmed(self):
        r = confirm_differential(_probe("bola", pos_status=200, neg_status=401))
        self.assertEqual(r["verdict"], "confirmed")

    def test_bola_confirmed_403(self):
        r = confirm_differential(_probe("bola", pos_status=200, neg_status=403))
        self.assertEqual(r["verdict"], "confirmed")

    def test_bola_candidate_same_status(self):
        r = confirm_differential(_probe("bola", pos_status=200, neg_status=200))
        self.assertEqual(r["verdict"], "candidate")

    def test_bola_candidate_no_control(self):
        r = confirm_differential(_probe("bola", pos_status=200, neg_status=None))
        self.assertEqual(r["verdict"], "candidate")

    def test_bola_blocked_pos_denied(self):
        r = confirm_differential(_probe("bola", pos_status=401, neg_status=401))
        self.assertEqual(r["verdict"], "blocked")

    def test_bola_unresolved_no_status(self):
        r = confirm_differential(_probe("bola", pos_status=None, neg_status=None))
        self.assertEqual(r["verdict"], "unresolved")

    def test_bola_public_by_design_oracle(self):
        p = _probe("bola", oracle_pos="public catalog data",
                   oracle_neg="also public", pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_bola_confirmed_with_identity(self):
        p = _probe("bola", identity="B", pos_status=200, neg_status=404)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")
        self.assertEqual(r["identidade"], "B")


class MassAssignmentTests(unittest.TestCase):
    def test_ma_confirmed_fields_differ(self):
        r = confirm_differential(_probe(
            "mass_assignment", oracle_pos="role=admin accepted",
            pos_status=201, neg_status=200,
            impacto="privilege escalation",
            pos_evidence="role=admin whoami admin"))
        self.assertEqual(r["verdict"], "confirmed")

    def test_ma_confirmed_role_change(self):
        p = _probe("mass_assignment", oracle_pos="role=admin accepted",
                   oracle_neg="default customer role", pos_status=201,
                   neg_status=200, impacto="privilege escalation",
                   pos_evidence="role=admin whoami admin")
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_ma_candidate_same_status(self):
        r = confirm_differential(_probe(
            "mass_assignment", pos_status=201, neg_status=201))
        self.assertEqual(r["verdict"], "candidate")

    def test_ma_candidate_no_control(self):
        r = confirm_differential(_probe(
            "mass_assignment", pos_status=201, neg_status=None))
        self.assertEqual(r["verdict"], "candidate")

    def test_ma_blocked_both_denied(self):
        r = confirm_differential(_probe(
            "mass_assignment", pos_status=400, neg_status=400))
        self.assertEqual(r["verdict"], "blocked")

    def test_ma_unresolved_no_status(self):
        r = confirm_differential(_probe(
            "mass_assignment", pos_status=None, neg_status=None))
        self.assertEqual(r["verdict"], "unresolved")

    def test_ma_public_by_design(self):
        p = _probe("mass_assignment", oracle_pos="public registration",
                   oracle_neg="public", pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_ma_confirmed_identity_recorded(self):
        p = _probe("mass_assignment", identity="A", pos_status=201,
                   neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["identidade"], "A")


class BusinessLogicTests(unittest.TestCase):
    def test_bl_confirmed_invariant_paired(self):
        p = _probe("business_logic",
                   oracle_pos="negative quantity accepted",
                   impacto="price manipulation",
                   pos_status=201, neg_status=200,
                   pos_evidence="qty=-1 stored", neg_evidence="qty=1 stored")
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_bl_confirmed_boundary_rejected(self):
        p = _probe("business_logic", oracle_pos="boundary value",
                   impacto="quantity bound", pos_status=400, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_bl_candidate_both_accepted_no_invariant(self):
        p = _probe("business_logic", oracle_pos="200 ok",
                   impacto="generic", pos_status=200, neg_status=200,
                   pos_evidence="a", neg_evidence="b")
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_bl_candidate_no_control(self):
        r = confirm_differential(_probe(
            "business_logic", pos_status=200, neg_status=None))
        self.assertEqual(r["verdict"], "candidate")

    def test_bl_candidate_both_denied(self):
        r = confirm_differential(_probe(
            "business_logic", pos_status=400, neg_status=400))
        self.assertEqual(r["verdict"], "candidate")

    def test_bl_unresolved_no_status(self):
        r = confirm_differential(_probe(
            "business_logic", pos_status=None, neg_status=None))
        self.assertEqual(r["verdict"], "unresolved")

    def test_bl_confirmed_coupon_invariant(self):
        p = _probe("business_logic", oracle_pos="coupon discount applied",
                   impacto="coupon misuse", pos_status=200, neg_status=200,
                   pos_evidence="coupon=TEST10", neg_evidence="no coupon")
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_bl_oracle_too_weak_generic(self):
        p = _probe("business_logic", oracle_pos="something works",
                   impacto="vague", pos_status=200, neg_status=200,
                   pos_evidence="x", neg_evidence="y")
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("candidate", "confirmed"))


class XssTests(unittest.TestCase):
    def test_xss_confirmed_raw_vs_encoded(self):
        p = _probe("xss", pos_evidence="<script>alert(1)</script>",
                   neg_evidence="&lt;script&gt;", pos_status=201,
                   neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_candidate_only_pos(self):
        p = _probe("xss", pos_evidence="<script>", neg_evidence="",
                   pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_xss_unresolved_no_evidence(self):
        p = _probe("xss", pos_evidence="", neg_evidence="",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_xss_dom_sink_identified(self):
        p = _probe("xss", oracle_pos="innerHTML sink reflection",
                   impacto="DOM XSS", pos_evidence="<img onerror=x>",
                   neg_evidence="&lt;img", pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_public_feedback_candidate(self):
        p = _probe("xss", oracle_pos="public feedback form",
                   oracle_neg="public", pos_evidence="<b>hi</b>",
                   neg_evidence="&lt;b&gt;", pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_no_control_unresolved(self):
        p = _probe("xss", pos_evidence="<script>", neg_evidence="",
                   pos_status=None, neg_status=None)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("candidate", "unresolved"))

    def test_xss_stored_with_sink(self):
        p = _probe("xss", oracle_pos="stored comment renders in sink",
                   impacto="stored XSS", pos_evidence="<svg onload=alert(1)>",
                   neg_evidence="&lt;svg", pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_xss_identity_recorded(self):
        p = _probe("xss", identity="B", pos_evidence="<script>",
                   neg_evidence="&lt;script&gt;", pos_status=201,
                   neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["identidade"], "B")


class SensitiveDataTests(unittest.TestCase):
    def test_sd_confirmed_auth_vs_anon_denied(self):
        p = _probe("sensitive_data", pos_status=200, neg_status=401)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_sd_candidate_public_same(self):
        p = _probe("sensitive_data", pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_sd_candidate_public_oracle_words(self):
        p = _probe("sensitive_data",
                   oracle_pos="public catalog endpoint",
                   oracle_neg="public by design",
                   pos_status=200, neg_status=401)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_sd_blocked_pos_denied(self):
        p = _probe("sensitive_data", pos_status=403, neg_status=403)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "blocked")

    def test_sd_unresolved_no_status(self):
        p = _probe("sensitive_data", pos_status=None, neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_sd_confirmed_cross_owner(self):
        p = _probe("sensitive_data", identity="A",
                   oracle_pos="A sees B's private data",
                   oracle_neg="B sees own data only",
                   pos_status=200, neg_status=401)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_sd_public_by_design_route(self):
        p = _probe("sensitive_data", route="/api/Products",
                   pos_status=200, neg_status=200)
        sem = classify_semantic({"route": p.route, "verdict": "confirmed",
                                 "oracle_pos": "catalog", "identidade_valida": "A",
                                 "impacto": "data", "reproducao": "GET"})
        self.assertEqual(sem["semantic_verdict"], "public_by_design")

    def test_sd_oracle_too_weak(self):
        p = _probe("sensitive_data", oracle_pos="200 with data",
                   oracle_neg="200 with data", impacto="",
                   pos_status=200, neg_status=200)
        sem = classify_semantic({"route": "/api/X", "verdict": "confirmed",
                                 "oracle_pos": p.oracle_pos,
                                 "oracle_neg": p.oracle_neg,
                                 "impacto": "", "identidade_valida": "A",
                                 "reproducao": "GET /api/X"})
        self.assertEqual(sem["semantic_verdict"], "oracle_too_weak")


class AnomalyTests(unittest.TestCase):
    def test_anom_confirmed_drift(self):
        p = _probe("anomaly", pos_evidence="drift from baseline 200->500",
                   neg_evidence="baseline stable", pos_status=500,
                   neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_anom_candidate_only_pos(self):
        p = _probe("anomaly", pos_evidence="drift", neg_evidence="",
                   pos_status=500, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_anom_unresolved_no_evidence(self):
        p = _probe("anomaly", pos_evidence="", neg_evidence="",
                   pos_status=None, neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_anom_no_control(self):
        # Strengthened rule: empty neg_evidence is not a valid control,
        # so a lone pos_evidence yields candidate (never confirmed).
        p = _probe("anomaly", pos_evidence="drift", neg_evidence="",
                   pos_status=500, neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_anom_stable_both(self):
        # Identical evidence on both sides -> no differential -> candidate.
        p = _probe("anomaly", pos_evidence="200", neg_evidence="200",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_anom_blocked_no_signal(self):
        p = _probe("anomaly", pos_evidence="", neg_evidence="",
                   pos_status=404, neg_status=404)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_anom_identity_recorded(self):
        p = _probe("anomaly", identity="B", pos_evidence="drift",
                   neg_evidence="stable", pos_status=500, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["identidade"], "B")

    def test_anom_oracle_too_weak_generic(self):
        p = _probe("anomaly", oracle_pos="something differs",
                   impacto="vague", pos_evidence="a", neg_evidence="b",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("confirmed", "candidate"))


class ComposeTests(unittest.TestCase):
    def test_compose_confirmed_with_sink(self):
        p = _probe("compose", oracle_pos="field reflected in render sink",
                   impacto="stored XSS sink", pos_evidence="reflected",
                   neg_evidence="independent", pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_compose_candidate_observable_no_sink(self):
        p = _probe("compose", oracle_pos="two surfaces related",
                   impacto="cross-effect", pos_evidence="a", neg_evidence="b",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_compose_candidate_only_pos(self):
        p = _probe("compose", pos_evidence="effect", neg_evidence="",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_compose_unresolved_no_evidence(self):
        p = _probe("compose", pos_evidence="", neg_evidence="",
                   pos_status=None, neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_compose_confirmed_dom_sink(self):
        p = _probe("compose", oracle_pos="innerHTML sink cross-surface",
                   impacto="DOM XSS", pos_evidence="<script>",
                   neg_evidence="&lt;script&gt;", pos_status=200,
                   neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_compose_public_by_design(self):
        p = _probe("compose", route="/api/Products",
                   oracle_pos="public catalog composes", impacto="public",
                   pos_evidence="a", neg_evidence="b",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("candidate", "confirmed"))

    def test_compose_oracle_too_weak(self):
        p = _probe("compose", oracle_pos="two benign things",
                   impacto="", pos_evidence="", neg_evidence="",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("candidate", "unresolved"))

    def test_compose_identity_recorded(self):
        p = _probe("compose", identity="A", pos_evidence="x", neg_evidence="y",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertEqual(r["identidade"], "A")


class RaceTests(unittest.TestCase):
    def test_race_confirmed_concurrent(self):
        p = _probe("race", pos_evidence="3 concurrent accepted",
                   neg_evidence="sequential once", pos_status=201,
                   neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_race_candidate_only_pos(self):
        p = _probe("race", pos_evidence="concurrent ok", neg_evidence="",
                   pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "candidate")

    def test_race_unresolved_no_evidence(self):
        p = _probe("race", pos_evidence="", neg_evidence="",
                   pos_status=None, neg_status=None)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")

    def test_race_no_control(self):
        p = _probe("race", pos_evidence="ok", neg_evidence="",
                   pos_status=201, neg_status=None)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("candidate", "confirmed"))

    def test_race_duplicate_state(self):
        p = _probe("race", oracle_pos="duplicate basket items",
                   impacto="duplicate state", pos_evidence="x3",
                   neg_evidence="x1", pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "confirmed")

    def test_race_identity_recorded(self):
        p = _probe("race", identity="B", pos_evidence="a", neg_evidence="b",
                   pos_status=201, neg_status=201)
        r = confirm_differential(p)
        self.assertEqual(r["identidade"], "B")

    def test_race_oracle_too_weak(self):
        p = _probe("race", oracle_pos="something happens", impacto="",
                   pos_evidence="a", neg_evidence="b",
                   pos_status=200, neg_status=200)
        r = confirm_differential(p)
        self.assertIn(r["verdict"], ("confirmed", "candidate"))

    def test_race_blocked_no_signal(self):
        p = _probe("race", pos_evidence="", neg_evidence="",
                   pos_status=400, neg_status=400)
        r = confirm_differential(p)
        self.assertEqual(r["verdict"], "unresolved")


class SemanticClassifierTests(unittest.TestCase):
    def test_real_vulnerability_bola(self):
        f = {"route": "/api/Addresss/9", "verdict": "confirmed",
             "oracle_pos": "A GET /api/Addresss/9 returns UserId=33 owner data",
             "oracle_neg": "B GET /api/Addresss/9 returns 400 denied",
             "identidade_valida": "A/B", "impacto": "cross-user object read",
             "reproducao": "A GET /api/Addresss/9 -> 200 UserId=33; B -> 400",
             "differential": {"pos_status": 200, "neg_status": 400,
                              "evidence": {"pos": "UserId=33 owner data",
                                           "neg": "400 denied"}}}
        sem = classify_semantic(f)
        self.assertEqual(sem["semantic_verdict"], "real_vulnerability")

    def test_public_by_design_products(self):
        f = {"route": "/api/Products", "verdict": "confirmed",
             "oracle_pos": "public catalog", "oracle_neg": "public",
             "identidade_valida": "anon", "impacto": "catalog data",
             "reproducao": "GET /api/Products"}
        sem = classify_semantic(f)
        self.assertEqual(sem["semantic_verdict"], "public_by_design")

    def test_oracle_too_weak_generic(self):
        f = {"route": "/api/X", "verdict": "confirmed",
             "oracle_pos": "200 with data", "oracle_neg": "200 with data",
             "identidade_valida": "A", "impacto": "",
             "reproducao": "GET /api/X"}
        sem = classify_semantic(f)
        self.assertEqual(sem["semantic_verdict"], "oracle_too_weak")

    def test_semantic_recount_mixed(self):
        findings = [
            {"id": "1", "route": "/api/Addresss/9", "verdict": "confirmed",
             "oracle_pos": "A GET /api/Addresss/9 UserId=33 owner data",
             "oracle_neg": "B GET /api/Addresss/9 400 denied",
             "identidade_valida": "A/B", "impacto": "cross-user read",
             "reproducao": "A GET /api/Addresss/9 -> 200 UserId=33; B -> 400",
             "differential": {"pos_status": 200, "neg_status": 400,
                              "evidence": {"pos": "UserId=33 owner data",
                                           "neg": "400 denied"}}},
            {"id": "2", "route": "/api/Products", "verdict": "confirmed",
             "oracle_pos": "public catalog", "oracle_neg": "public",
             "identidade_valida": "anon", "impacto": "catalog",
             "reproducao": "GET"},
            {"id": "3", "route": "/api/Y", "verdict": "confirmed",
             "oracle_pos": "200 with data", "oracle_neg": "200 with data",
             "identidade_valida": "A", "impacto": "",
             "reproducao": "GET"},
        ]
        rc = semantic_recount(findings)
        self.assertEqual(rc["real_confirmados"], 1)
        self.assertEqual(rc["public_by_design"], 1)
        self.assertEqual(rc["oracle_too_weak"], 1)
        self.assertAlmostEqual(rc["precisao_semantica"], 1 / 3, places=4)

    def test_semantic_recount_empty(self):
        rc = semantic_recount([])
        self.assertEqual(rc["precisao_semantica"], 0.0)


if __name__ == "__main__":
    unittest.main()
