"""Benchmark da capacidade ofensiva contra o laboratório sintético local.

Mede precisão/recall dos achados confirmados contra o gabarito em duas variantes
de rota (v1 e v2, caminhos diferentes) e avalia o ganho do RAG por leave-one-out.
Tudo é reproduzível e não toca a rede externa.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from . import agent, lab, rag
from .http import Target
from .store import Store, init_campaign

VARIANTS = ("v1", "v2")


def _f1(precision: float, recall: float) -> float:
    return round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0


def rag_eval(k: int = 3) -> dict[str, Any]:
    """Consulta RAG com os sinais de cada padrão e mede se o padrão certo é recuperado.

    Baseline aleatório para top-1 = 1/N (N padrões no catálogo); o ganho é a
    diferença entre a recuperação top-1 e esse baseline.
    """
    patterns = rag.load_seed()
    kb = rag.PatternKB(":memory:")
    try:
        kb.ingest(patterns)
        hits1 = hitsk = 0
        mrr_total = 0.0
        for pattern in patterns:
            query = " ".join(pattern["recognition_signals"])
            results = kb.query(query, k=len(patterns))
            rank = next((i + 1 for i, r in enumerate(results) if r["id"] == pattern["id"]), None)
            if rank:
                mrr_total += 1.0 / rank
                if rank == 1:
                    hits1 += 1
                if rank <= k:
                    hitsk += 1
    finally:
        kb.close()
    n = len(patterns)
    baseline = 1.0 / n if n else 0.0
    top1 = round(hits1 / n, 4) if n else 0.0
    return {
        "queries": n,
        "k": k,
        "recall_at_1": top1,
        "recall_at_k": round(hitsk / n, 4) if n else 0.0,
        "mrr": round(mrr_total / n, 4) if n else 0.0,
        "random_baseline_top1": round(baseline, 4),
        "recall_at_1_uplift": round(top1 - baseline, 4),
    }


def _run_variant(variant: str) -> dict[str, Any]:
    server = lab.start(variant)
    workdir = Path(tempfile.mkdtemp(prefix=f"dany-offensive-bench-{variant}-"))
    started = time.monotonic()
    store = None
    previous_env = {key: os.environ.get(key) for key in ("DANY_AUTH_A", "DANY_AUTH_B")}
    try:
        init_campaign(workdir, server.url, mutation=True, max_requests=300)
        store = Store(workdir)
        target = Target(store)
        os.environ["DANY_AUTH_A"] = f"Authorization: Bearer {lab.TOKENS['alice']}"
        os.environ["DANY_AUTH_B"] = f"Authorization: Bearer {lab.TOKENS['bob']}"
        run = agent.run(store, target)
        duration_ms = int((time.monotonic() - started) * 1000)
        findings = store.list_findings()
        got = {(f["klass"], f["path"]) for f in findings}
        truth = {(g["klass"], g["path"]) for g in server.ground_truth}
        tp, fp, fn = got & truth, got - truth, truth - got
        precision = round(len(tp) / len(got), 4) if got else 0.0
        recall = round(len(tp) / len(truth), 4) if truth else 0.0
        return {
            "variant": variant,
            "passed": not fp and not fn and len(tp) == len(truth),
            "truth": len(truth),
            "detected": len(got),
            "true_positives": len(tp),
            "false_positives": len(fp),
            "false_negatives": len(fn),
            "precision": precision,
            "recall": recall,
            "f1": _f1(precision, recall),
            "requests": store.request_count(),
            "duration_ms": duration_ms,
            "findings": sorted(f"{klass} {path}" for klass, path in got),
            "missed": sorted(f"{klass} {path}" for klass, path in fn),
            "extra": sorted(f"{klass} {path}" for klass, path in fp),
            "chains": len(store.list_chains()),
            "partial": bool(run.get("partial")),
            "complete": bool(run.get("complete")),
        }
    finally:
        for key, value in previous_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        if store is not None:
            store.close()
        server.stop()
        shutil.rmtree(workdir, ignore_errors=True)


def run_lab_bench(
    *, out_path: str | Path | None = None, variants: tuple[str, ...] = VARIANTS
) -> dict[str, Any]:
    runs = [_run_variant(variant) for variant in variants]
    total_truth = sum(r["truth"] for r in runs)
    total_detected = sum(r["detected"] for r in runs)
    total_tp = sum(r["true_positives"] for r in runs)
    total_fp = sum(r["false_positives"] for r in runs)
    total_fn = sum(r["false_negatives"] for r in runs)
    precision = round(total_tp / total_detected, 4) if total_detected else 0.0
    recall = round(total_tp / total_truth, 4) if total_truth else 0.0
    result: dict[str, Any] = {
        "benchmark": "offensive-lab-v2",
        "passed": all(r["passed"] for r in runs),
        "variants": list(variants),
        "runs": runs,
        "truth": total_truth,
        "detected": total_detected,
        "true_positives": total_tp,
        "false_positives": total_fp,
        "false_negatives": total_fn,
        "precision": precision,
        "recall": recall,
        "f1": _f1(precision, recall),
        "requests": sum(r["requests"] for r in runs),
        "duration_ms": sum(r["duration_ms"] for r in runs),
        "chains": sum(r["chains"] for r in runs),
        "partial": any(r["partial"] for r in runs),
        "complete": all(r["complete"] for r in runs),
        "rag_eval": rag_eval(),
    }
    if out_path:
        path = Path(out_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result
