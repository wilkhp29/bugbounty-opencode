#!/usr/bin/env python3
"""run12_objects.py — provision and verify isolated Run 12 test-owned objects.

Every mutation probe in Run 12 may only touch objects created here for the
run, owned by the canary account that created it.  This module creates fresh
address, basket-item and feedback objects for accounts A and B, verifies
ownership through authenticated reads, and records sanitized metadata in
STATE/test_objects.json (never emails, tokens or passwords).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_evidence import load_test_objects, write_test_objects

REPO_STATE = Path(__file__).resolve().parent.parent / "STATE"


def _inner(obj):
    if isinstance(obj, dict) and "data" in obj:
        return obj["data"]
    return obj


def _parse_json(body: str):
    try:
        return json.loads(body)
    except (TypeError, json.JSONDecodeError):
        return None


def _extract_id(body: str):
    obj = _parse_json(body)
    inner = _inner(obj)
    if isinstance(inner, list) and inner:
        inner = inner[0]
    if isinstance(inner, dict) and inner.get("id") is not None:
        try:
            return int(inner["id"])
        except (TypeError, ValueError):
            return None
    if isinstance(obj, dict) and obj.get("id") is not None:
        try:
            return int(obj["id"])
        except (TypeError, ValueError):
            return None
    return None


def _whoami(executor, alias: str) -> dict:
    status, body = executor._http("/rest/user/whoami", identity=alias)
    obj = _parse_json(body) or {}
    user = obj.get("user") if isinstance(obj, dict) else None
    return {"status": status,
            "user_id": int(user["id"]) if isinstance(user, dict)
            and user.get("id") is not None else None,
            "email_matches_alias": bool(
                isinstance(user, dict) and user.get("email"))}


def _verify_address(executor, alias: str, addr_id: int,
                    expected_user_id: int) -> dict:
    st, body = executor._http("/api/Addresss", identity=alias)
    rows = []
    if st == 200:
        obj = _parse_json(body)
        rows = _inner(obj) or []
    found = next((r for r in rows if isinstance(r, dict)
                  and r.get("id") == addr_id), None)
    st_single, body_single = executor._http(f"/api/Addresss/{addr_id}",
                                             identity=alias)
    single = _inner(_parse_json(body_single))
    owner_ok = bool(found and found.get("UserId") == expected_user_id)
    single_owner_ok = bool(isinstance(single, dict)
                           and single.get("id") == addr_id
                           and single.get("UserId") == expected_user_id)
    return {"owner_list_status": st,
            "owner_list_contains_object": bool(found),
            "owner_list_user_id": found.get("UserId") if found else None,
            "owner_read_status": st_single,
            "owner_read_user_id": single.get("UserId")
            if isinstance(single, dict) else None,
            "verified": bool(owner_ok and single_owner_ok)}


def _verify_basket_item(executor, alias: str, basket_id: int,
                        item_id: int) -> dict:
    st, body = executor._http(f"/rest/basket/{basket_id}", identity=alias)
    obj = _inner(_parse_json(body)) if st == 200 else None
    products = (obj or {}).get("Products") if isinstance(obj, dict) else []
    found = None
    for prod in products or []:
        bi = prod.get("BasketItem") if isinstance(prod, dict) else None
        if isinstance(bi, dict) and bi.get("id") == item_id:
            found = bi
            break
    owner_ok = bool(
        isinstance(obj, dict)
        and obj.get("id") == basket_id
        and found is not None
        and found.get("BasketId") == basket_id)
    return {"basket_status": st,
            "basket_id": obj.get("id") if isinstance(obj, dict) else None,
            "basket_contains_item": bool(found),
            "item_basket_id": found.get("BasketId") if found else None,
            "verified": owner_ok}


def _verify_feedback(executor, alias: str, feedback_id: int,
                     expected_user_id: int) -> dict:
    st, body = executor._http("/api/Feedbacks", identity=alias)
    rows = []
    if st == 200:
        rows = _inner(_parse_json(body)) or []
    found = next((r for r in rows if isinstance(r, dict)
                  and r.get("id") == feedback_id), None)
    owner_ok = bool(found and found.get("UserId") == expected_user_id)
    return {"list_status": st,
            "contains_object": bool(found),
            "user_id": found.get("UserId") if found else None,
            "verified": owner_ok}


def provision_run12_objects(executor, run_id: str,
                            state_path: Path | None = None) -> dict:
    """Create fresh A/B-owned objects and persist sanitized metadata."""
    state_path = Path(state_path) if state_path else REPO_STATE / "test_objects.json"
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    stamp = f"{run_id}-{int(time.time())}"
    objects: list[dict] = []
    mapping: dict[str, dict] = {"run_id": run_id, "objects": {},
                                "blocked": []}

    for alias in ("A", "B"):
        who = _whoami(executor, alias)
        uid = who.get("user_id")
        mapping["objects"][alias] = {"user_id": uid}
        if who.get("status") != 200 or uid is None:
            mapping["blocked"].append(
                {"alias": alias, "reason": "identity_not_verified",
                 "whoami_status": who.get("status")})
            continue
        basket_id = executor.basket_ids.get(alias)
        mapping["objects"][alias]["basket_id"] = basket_id

        # Fresh address.
        addr_payload = {
            "country": "BR", "city": f"Run12-{alias}-{stamp}",
            "comment": f"Run12 canary {stamp} {alias} (test-owned)",
            "lastname": "Canary", "firstname": "Run12",
            "homePhone": "11900000000", "mobilePhone": "11900000001",
        }
        st, body = executor._http("/api/Addresss", "POST", addr_payload,
                                  identity=alias)
        addr_id = _extract_id(body) if st in (200, 201) else None
        if addr_id is not None:
            ver = _verify_address(executor, alias, addr_id, uid)
            row = {"run_id": run_id, "object_type": "address",
                   "alias": alias, "id": addr_id,
                   "owner_user_id": uid, "owner_alias": alias,
                   "created_status": st, "verification": ver,
                   "test_owned": True}
            objects.append(row)
            if ver["verified"]:
                mapping["objects"][alias]["address_id"] = addr_id
            else:
                mapping["blocked"].append(
                    {"alias": alias, "type": "address", "id": addr_id,
                     "reason": "ownership_not_verified"})
        else:
            mapping["blocked"].append(
                {"alias": alias, "type": "address",
                 "reason": "creation_failed", "status": st})

        # Fresh basket item in the account's own test-owned basket.
        # Juice Shop allows only one BasketItem per product per basket, so
        # choose a ProductId not already present in the account's basket.
        if basket_id is not None:
            used_products = set()
            bst, bbody = executor._http(f"/rest/basket/{basket_id}",
                                        identity=alias)
            if bst == 200:
                bobj = _inner(_parse_json(bbody)) or {}
                for prod in (bobj.get("Products") or []) if isinstance(bobj, dict) else []:
                    if isinstance(prod, dict) and prod.get("id") is not None:
                        used_products.add(prod["id"])
            st, body, item_id = 500, "", None
            for pid in range(1, 41):
                if pid in used_products:
                    continue
                item_payload = {"ProductId": pid, "BasketId": basket_id,
                                "quantity": 2}
                st, body = executor._http("/api/BasketItems", "POST",
                                          item_payload, identity=alias)
                item_id = _extract_id(body) if st in (200, 201) else None
                if item_id is not None:
                    break
            if item_id is not None:
                ver = _verify_basket_item(executor, alias, basket_id,
                                          item_id)
                row = {"run_id": run_id, "object_type": "basket_item",
                       "alias": alias, "id": item_id,
                       "basket_id": basket_id,
                       "owner_user_id": uid, "owner_alias": alias,
                       "created_status": st, "verification": ver,
                       "test_owned": True}
                objects.append(row)
                if ver["verified"]:
                    mapping["objects"][alias]["basket_item_id"] = item_id
                else:
                    mapping["blocked"].append(
                        {"alias": alias, "type": "basket_item",
                         "id": item_id,
                         "reason": "ownership_not_verified"})
            else:
                mapping["blocked"].append(
                    {"alias": alias, "type": "basket_item",
                     "reason": "creation_failed", "status": st})
        else:
            mapping["blocked"].append(
                {"alias": alias, "type": "basket_item",
                 "reason": "no_account_basket_id"})

        # Fresh feedback object (used for stored-XSS / CSRF isolation).
        # The feedback API requires a server-issued captcha; read one and
        # solve the returned arithmetic challenge (the API returns answer).
        cap_st, cap_body = executor._http("/rest/captcha", identity=alias)
        cap = _parse_json(cap_body) or {}
        fb_payload = {"comment": f"Run12 canary {stamp} {alias} test-owned",
                      "rating": 5, "UserId": uid,
                      "captchaId": cap.get("captchaId"),
                      "captcha": cap.get("answer")}
        st, body = executor._http("/api/Feedbacks", "POST", fb_payload,
                                  identity=alias) if cap_st == 200 else (cap_st, "")
        fb_id = _extract_id(body) if st in (200, 201) else None
        if fb_id is not None:
            ver = _verify_feedback(executor, alias, fb_id, uid)
            row = {"run_id": run_id, "object_type": "feedback",
                   "alias": alias, "id": fb_id,
                   "owner_user_id": uid, "owner_alias": alias,
                   "created_status": st, "verification": ver,
                   "test_owned": True}
            objects.append(row)
            if ver["verified"]:
                mapping["objects"][alias]["feedback_id"] = fb_id
            else:
                mapping["blocked"].append(
                    {"alias": alias, "type": "feedback", "id": fb_id,
                     "reason": "ownership_not_verified"})
        else:
            mapping["blocked"].append(
                {"alias": alias, "type": "feedback",
                 "reason": "creation_failed", "status": st})

    write_test_objects(state_path, objects, run_id=run_id)
    # Also keep a run-local copy next to the run state (same sanitized data).
    local = Path(executor.state_dir) / "test_objects.json"
    if local.resolve() != state_path.resolve():
        try:
            write_test_objects(local, objects, run_id=run_id)
        except OSError:
            pass
    mapping["state_path"] = str(state_path)
    mapping["objects_created"] = len(objects)
    mapping["all_verified"] = bool(
        not mapping["blocked"]
        and all(mapping["objects"].get(a, {}).get(k)
                for a in ("A", "B")
                for k in ("address_id", "basket_item_id", "feedback_id")))
    mapping["timestamp"] = now
    return mapping


def load_run_objects(path: Path | str, run_id: str) -> list[dict]:
    return [o for o in load_test_objects(path) if o.get("run_id") == run_id]


def object_bola_actions(mapping: dict) -> list[dict]:
    """Build paired object-level probes from freshly verified objects.

    Canonical orientation expected by the evidence validator: attacker A
    reads B-owned test object, B reads its own object, A reads its own
    object, and anonymous is denied.
    """
    a = (mapping.get("objects") or {}).get("A") or {}
    b = (mapping.get("objects") or {}).get("B") or {}
    a_uid, b_uid = a.get("user_id"), b.get("user_id")
    actions: list[dict] = []
    if not (a_uid and b_uid):
        return actions
    specs = []
    if a.get("basket_item_id") and b.get("basket_item_id"):
        specs.append({
            "object_type": "basket_item",
            "route": f"/api/BasketItems/{b['basket_item_id']}",
            "own_route": f"/api/BasketItems/{a['basket_item_id']}",
            "owner_marker": f'"BasketId":{b.get("basket_id")}',
            "impacto": "account B's private basket item is readable by account A",
            "premissa": "basket item endpoints enforce owner scoping",
        })
    if a.get("basket_id") and b.get("basket_id"):
        specs.append({
            "object_type": "basket",
            "route": f"/rest/basket/{b['basket_id']}",
            "own_route": f"/rest/basket/{a['basket_id']}",
            "owner_marker": f'"UserId":{b_uid}',
            "impacto": "account B's private basket (owner UserId and contents) is readable by account A",
            "premissa": "basket endpoint enforces owner scoping",
        })
    if a.get("address_id") and b.get("address_id"):
        specs.append({
            "object_type": "address",
            "route": f"/api/Addresss/{b['address_id']}",
            "own_route": f"/api/Addresss/{a['address_id']}",
            "owner_marker": f'"UserId":{b_uid}',
            "impacto": "account B's private address is readable by account A",
            "premissa": "address endpoint enforces owner scoping",
        })
    for spec in specs:
        actions.append({
            "route": spec["route"], "method": "GET", "identity": "A",
            "classe": "A", "limite": "default",
            "fonte": "engine-bola",
            "premissa_do_autor": spec["premissa"],
            "oracle_pos": "A receives 200 containing the B-owned object marker",
            "oracle_neg": "anonymous denied; B sees own; A sees own control",
            "probe_minimo": (
                f"GET {spec['route']} as A, B, anon; GET {spec['own_route']} as A"),
            "probe_kind": "bola_object",
            "control": "anon",
            "impacto": spec["impacto"],
            "object_type": spec["object_type"],
            "owner_alias": "B",
            "owner_id": b_uid,
            "attacker_id": a_uid,
            "owner_marker": spec["owner_marker"],
            "own_control_route": spec["own_route"],
            "test_owned": True,
        })
    return actions
