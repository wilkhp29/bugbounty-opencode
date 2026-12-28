# EvidenceRecorder bypass — Run 18

Synthetic-only acceptance test, no target traffic: `scripts/test_run18_evidence_bypass.py`, 4/4 passed. Disabled path returns candidate with no file and cannot be confirmed; enabled path calls EvidenceRecorder and persists file; requested candidate remains candidate. Runtime limitation: this test exercises a small synthetic wrapper, not the active production runner with EvidenceRecorder physically disabled. Therefore the requested full runtime wiring invariant is only partially proven; no claim that every active path fails closed when recorder is removed.
