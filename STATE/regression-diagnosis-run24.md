# BOLA verdict regression — Run 24

Path check passed; SCOPE is ESTRITA. Requested Run12 filename was absent; compared Run16 evidence `STATE/evidence/run16-bola-c703e63f91.json`.

## Cause

Run16 evidence has `response_evidence.paired_responses` containing `a_on_a`, `a_on_b`, `b_on_b`, `anon_on_b`; top-level `attacker_id=55`, `owner_id=56`, `owner_marker=23`; and the A-on-B response contains `id=49`, `BasketId=23`, `ProductId=1`. Its verdict is confirmed.

Run23 evidence has the same successful statuses (foreign 200, owner 200, own 200, anonymous 401), so `confirm_differential()` at `scripts/bb_finding.py:94-100` semantically returns confirmed. But `EvidenceRecorder.persist()` (`scripts/bb_evidence.py:484-490`) applies stricter `validate_evidence_record()` checks (`:265-299`) and downgraded to candidate: Run23 lacks top-level attacker/owner IDs and owner_marker. Its A-on-B pair had `owner_marker:null`. Wrapper `bola_probe_common.py` passed user IDs in `details` under other keys and never passed BasketId as owner marker. `bb_session.Session.create_canary()` (`scripts/bb_session.py:71-89`) only returned statuses and a boolean; it discarded sanitized response bodies/owner field values. This is the exact regression; not an early return and not a higher semantic status bar.

## Corrective action and live revalidation outcome

Do not change the verdict bar. Typed owner marker for a basket item is its BasketId (not user ID). Current `create_canary()` does not expose it to the wrapper. Two acceptance executions performed in this run again returned candidate; evidence is schema-valid but lacks the required owner marker. Therefore the correction is **not complete**. Both BOLA classes must be reset to unresolved; no confirmed finding from Run24. Further live probes are stopped here rather than claiming a false positive or widening the validator.

The basket wrapper similarly retains only request statuses and does not capture the actual B-owned basket/Products owner marker needed for evidence. Any confirmed verdict must include actual sanitized owner-bound fields from the positive cross-account response, distinct A/B user identities, A-own and B-own controls, and anonymous denial. Do not fabricate these fields from the canary request or infer them from status.
