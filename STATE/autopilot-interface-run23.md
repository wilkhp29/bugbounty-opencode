# Autopilot interface — Run 23

Review of Run22 `scripts/bb_autopilot.py`: prior registry format used `probe_script=script:function`, but the dispatcher ignored the function name, launched the script as a subprocess with no `run(ctx)`, had no contract enforcement, no per-class evidence verification, and only an estimated remaining request budget. It could not meet the requested wiring invariants.

Stable wrapper contract adopted for Run23:

`run(ctx: dict) -> {verdict, evidence_path, requests_used, challenge_ids_moved, notes}`

`ctx` includes `scope_decision`, `max_requests`, `session_factory`, `evidence_recorder`, `budget`, plus run metadata. The driver will import the selected module and call the named function. A wrapper must use fresh fixtures, count every dispatched request, fail closed when its budget cannot safely cover the probe, synchronously persist a validated evidence JSON, and return a verdict. The autopilot verifies the reported path exists under campaign STATE, evidence JSON contract is valid, and actual wrapper request count is within remaining budget. The function name is no longer ignored. No ready status until live acceptance and tests pass.
