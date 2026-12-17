---
name: re-first
description: Reverse-engineer authorized web and mobile client artifacts collected during Recon, then create evidence-linked RE-first and role/action/object maps before hypotheses.
---

# RE-first

Run this stage immediately after Recon and before hypothesis generation. Consume
Recon's `RECON_CHECKPOINT`, `STATE/assets.jsonl`, `STATE/activity.log`, and the
static artifacts already saved under the current run's `STATE/tmp/`. Do not
repeat requests, crawl again, or download a file a second time. Check that each
input path resolves inside the current campaign workspace. If the checkpoint or
an artifact is missing, record the gap and ask Dany to resume Recon; never
substitute data from another campaign.

RE-first is a local static-analysis and synthesis pass. It does not send new
requests to the target and does not claim that a discovered string or code path
is reachable at runtime.

## Analyze

- Build a deduplicated inventory of saved same-origin HTML, JavaScript bundles
  and chunks, manifests, source maps, API specifications, and mobile artifacts.
- Extract client routes, API base paths and versions, methods, parameter and
  field names, feature flags, authorization decisions made in the client,
  identifiers such as `role`, `ownerId`, and object IDs, and workflow surfaces
  such as upload, export, invitation, payment, and account recovery when
  present.
- Link evidence across pages and artifacts to describe user roles, actions, and
  objects. Use only values and relationships supported by the saved files or
  Recon observations.
- For each signal, retain artifact path, SHA-256, line/offset or JSON path,
  source stage, and confidence. Label it `observed`, `inferred`, or `unknown`.
  Distinguish static discovery from behavior observed in HTTP traffic.
- Deduplicate routes and fields across chunks. Track referenced, analyzed,
  unavailable, and unreferenced same-origin artifacts separately. Do not
  interpret an unavailable file as empty or safe.
- Do not expose, copy into reports, or persist secret values, cookies, tokens,
  credentials, PII, or complete response bodies. Record only redacted
  references and the type/location of a sensitive-looking value.

## Produce the handoff

Write `STATE/re_first.md` with:

1. Recon checkpoint and artifact inventory references.
2. Routes/API methods and fields grouped by source artifact.
3. Client-side checks, roles, object identifiers, feature flags, and workflow
   transitions found, each with precise evidence pointers.
4. Version/technology evidence and confidence; use `unknown` when not proven.
5. Unavailable inputs, analysis limits, and unresolved questions.

Write `STATE/map.md` as a compact matrix of `role × action × object`, linking
each row to evidence in `re_first.md`. Mark unsupported cells `unknown`; do not
infer authorization rules from UI visibility alone. Keep both files within the
current run workspace and preserve prior history if resuming.

Before handing off, verify that every artifact named by Recon's checkpoint is
classified, that each extracted signal has provenance, and that the map links
to the corresponding evidence. Report counts from the inventory; do not
inflate completeness using checklist attempts or unverified strings.

## Gate to hypotheses

Hypothesis agents may start only after both handoff files exist, reference the
current run's Recon evidence, and distinguish observed/inferred/unknown
signals. Hypotheses must cite a specific RE-first evidence ID or path and the
security rule they would test. A static clue is a lead, not a confirmed bug.
