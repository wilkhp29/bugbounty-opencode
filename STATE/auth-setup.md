# Run 7 — authentication and canary

Existing test-owned accounts were used; no new account was created. Login response contains `authentication.{bid,token,umail}`. Identity validation works via `Cookie: token=<token>` to `/rest/user/whoami`; Bearer/JWT Authorization yielded an empty user object. See `STATE/whoami-formats.md`.

## New test-owned canary

Created a new test-only address through the ordinary authenticated endpoint with account A (`canary1`) using its `Authorization: Bearer` token, the transport accepted by the Address API. POST `/api/Addresss` returned HTTP 201. Synthetic marker values were used; no preexisting object was modified.

- `canary_id`: **7**
- `owner_alias`: **canary1**
- Account A GET `/api/Addresss/7`: HTTP 200, returned the marker address.
- Account B GET `/api/Addresss/7`: HTTP 400, no address data returned.

The object was found in account A's `/api/Addresss` list and had `UserId` present; subsequent authenticated GET confirmed the marker. The cross-account result was 400 rather than the expected 403/404; it does not expose the object, but this is recorded exactly rather than relabeled as 403/404.

## Gate 2

Identity: PASS for both accounts via whoami Cookie transport. Canary ownership/read: PASS for account A. Account B did not receive the object body (HTTP 400). **Gate 2 PASS for the stated non-disclosure criterion**, with the caveat that the denial status is 400. This is only the owned-canary setup/control; it is not a finding and no B–F testing is authorized by this artifact.
