#!/usr/bin/env python3
"""End-to-end checks for Dany RAG against disposable local ChromaDB/Ollama."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = Path(os.environ.get("DANY_RAG_BIN", ROOT / "rag/target/release/dany-rag"))


def invoke(*args: str, expected: int = 0) -> str:
    result = subprocess.run(
        [str(BINARY), *args],
        cwd=ROOT,
        env=os.environ.copy(),
        text=True,
        capture_output=True,
        timeout=90,
    )
    if result.returncode != expected:
        raise AssertionError(
            f"{BINARY.name} {args!r} returned {result.returncode}, expected {expected}; "
            f"stdout={result.stdout[-1000:]!r}, stderr={result.stderr[-1000:]!r}"
        )
    return result.stdout + result.stderr


def record(**overrides: str) -> dict[str, str]:
    item = {
        "id": "FIND-CI-BFLA",
        "program": "ci-program",
        "product": "Demo banking application",
        "product_version": "unknown",
        "surface": "web",
        "category": "authorization",
        "technique": "BFLA",
        "status": "confirmed",
        "summary": "A normal customer could open a staff-only account management page.",
        "lesson": "Test role checks on each privileged route with a least-privileged account and negative controls.",
        "evidence_summary": "Independent positive and negative controls reproduced the access-control failure twice.",
        "source_ref": "STATE/findings.jsonl#FIND-CI-BFLA",
    }
    item.update(overrides)
    return item


def main() -> None:
    if not BINARY.is_file():
        raise SystemExit(f"missing compiled CLI: {BINARY}")
    invoke("health")

    with tempfile.TemporaryDirectory(prefix="dany-rag-ci-") as temp:
        directory = Path(temp)
        confirmed = directory / "confirmed.json"
        confirmed.write_text(json.dumps(record()), encoding="utf-8")
        invoke("ingest", str(confirmed))

        rejected = directory / "rejected.json"
        rejected.write_text(
            json.dumps(record(
                id="CASE-CI-REJECTED",
                status="rejected",
                category="information_disclosure",
                technique="public documentation",
                summary="A public API specification listed routes but no protected data or action was exposed.",
                lesson="Do not report documentation exposure as an access-control flaw without impact evidence.",
                evidence_summary="No protected action or data impact was demonstrated during verification.",
                source_ref="STATE/candidates.jsonl#CASE-CI-REJECTED",
            )),
            encoding="utf-8",
        )
        invoke("ingest", str(rejected))

        # Semantically related wording that does not copy the stored sentence.
        learned = json.loads(invoke(
            "query", "--program", "ci-program", "--text",
            "Can an ordinary account reach the employee-only user administration screen?", "--n", "3",
        ))
        results = learned["results"]
        if not results or results[0]["id"] != "FIND-CI-BFLA":
            raise AssertionError(f"semantic retrieval missed the relevant verified case: {results!r}")
        statuses = {item["metadata"]["status"] for item in results}
        if statuses != {"confirmed", "rejected"}:
            raise AssertionError(f"confirmed and rejected memory states were not both retrieved: {statuses!r}")

        isolated = json.loads(invoke(
            "query", "--program", "different-program", "--text",
            "ordinary account reach employee user administration", "--n", "3",
        ))
        if isolated["results"]:
            raise AssertionError("query leaked memory across program boundaries")

        sensitive = directory / "sensitive.json"
        sensitive.write_text(
            json.dumps(record(
                id="CASE-CI-SECRET",
                lesson="password=must-not-enter-vector-database",
            )),
            encoding="utf-8",
        )
        invoke("ingest", str(sensitive), expected=1)

        after_rejection = json.loads(invoke(
            "query", "--program", "ci-program", "--text",
            "ordinary account reach employee user administration", "--n", "10",
        ))
        if any(item["id"] == "CASE-CI-SECRET" for item in after_rejection["results"]):
            raise AssertionError("secret-bearing case was stored despite validation")

    print("RAG integration passed: semantic retrieval, persistence, status, program isolation, and secret rejection.")


if __name__ == "__main__":
    main()
