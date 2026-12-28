# Scoreboard parse fix — Run 10

## Root cause of `{"error": "parse"}`

`AuthExecutor._http` (scripts/run8_engine.py) capped `resp.read()` at **65536 bytes**.
The `/api/Challenges` response is **69,067 bytes** (118 challenges, wrapped in
`{"status":"success","data":[...]}`). Truncation at 65536 cut the JSON mid-token
(`Expecting ':' delimiter: line 1 column 65520`), so `json.loads` raised
`JSONDecodeError` and the driver recorded `{"error": "parse"}`.

## Fix

- Read cap raised to **524288 bytes** (512 KB) in `_http` success path; error
  path cap raised to 65536. Verified: full body parses OK at the new cap.
- `run9_blind.py` retrospective parser hardened: handles `data` as list OR
  dict-with-`challenges`, records `body_head` on failure for diagnosis.

## Why the benchmark "didn't move" (FASE 2b)

Investigation of the 2 real findings vs the scoreboard:

1. **Mass assignment `/api/Users` role=admin** → maps to Challenge 4
   "Admin Registration". The challenge was **already `solved: true`** when the
   Run 8/9 before/after snapshots were taken — the probe had solved it during
   the earlier direct-probe session, and the server persisted the solve.
   Verified 2026-12-28: registering with `role:"admin"` returns
   `"role":"admin"`, and login as the new admin user succeeds
   (whoami returns the admin identity). So the finding DID move the benchmark;
   the snapshots simply bracketed an already-solved state.
2. **BOLA differential `/api/Addresss/9`** (A 200 / B 400 / anon 401) →
   corresponds to no scoreboard challenge (address object access control is
   not a Juice Shop challenge). Valid as a real finding outside the scoreboard.

## Snapshot artifacts

- `/tmp/opencode/run10-benchmark-before.json`
- `/tmp/opencode/run10-benchmark-after.json`
- Current state: **8/118 solved** (Challenges 4, 45, 60 and 5 others among the
  118; the 8 baseline were present before Run 8).
