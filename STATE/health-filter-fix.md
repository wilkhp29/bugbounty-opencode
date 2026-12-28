# Run 7 — Health session-directory filter

Implemented in `scripts/dany_health.py`:
- `profile()` now filters root, unarchived Dany sessions by exact resolved `session_v2.directory` (`:71-88` after change).
- CLI defaults `--directory` to `Path.cwd()`; `--all-directories` is explicit opt-out.
- Report includes `session_directory` and `directory_filter`.

Measured from `/home/wilkhp29/workroot/bugbounty-opencode` with `python3 scripts/dany_health.py --context-only`:
- matching directory: `/home/wilkhp29/workroot/bugbounty-opencode`
- samples 18, latest 68,181, peak 68,181, budget 32,000, over-budget 18/18 (213.07%), compactions 0.

The earlier 27 samples belonged to the sibling workspace. The project has its own 18 samples and is still over budget; this was not a false block for this checkout. Chat and project are distinct: sibling chat sample 27/latest 67,628; this project's selected Dany session sample 18/latest 68,181. The filter prevents cross-project attribution, but this health script is not the Run 7 loop budget gate.

No session IDs or message contents are emitted. `STATE/` records should be permission 0600.
