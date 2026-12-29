"""Medição de latência de respostas via callable fetch(path). Sem rede própria."""

from __future__ import annotations

import statistics
import time

def measure(fetch, path: str, n: int = 3) -> dict:
    samples: list[float] = []
    for _ in range(max(n, 1)):
        t0 = time.perf_counter()
        fetch(path)
        samples.append((time.perf_counter() - t0) * 1000.0)
    return {"median_ms": round(statistics.median(samples), 1), "samples": [round(s, 1) for s in samples]}

def is_delayed(baseline_ms: float, probe_ms: float, factor: float = 3.0, floor: float = 250.0) -> bool:
    return probe_ms >= max(baseline_ms * factor, baseline_ms + floor)
