"""Nuvem: bucket público (S3/GCS/Azure). O host da URL precisa estar no escopo."""
from __future__ import annotations

from .http import Target
from .store import Store

LIST_MARKERS = {
    "aws": ("<ListBucketResult", "<Contents>"),
    "gcs": ("<ListBucketResult", "<Contents>"),
    "azure": ("<EnumerationResults", "<Blob>"),
}


def bucket_urls(provider: str, name: str) -> list[str]:
    if provider == "aws":
        return [f"https://{name}.s3.amazonaws.com/", f"https://s3.amazonaws.com/{name}/"]
    if provider == "gcs":
        return [f"https://storage.googleapis.com/{name}/"]
    if provider == "azure":
        return [f"https://{name}.blob.core.windows.net/?comp=list"]
    raise ValueError(f"provedor desconhecido: {provider} (use aws, gcs ou azure)")


def probe_bucket(store: Store, target: Target, url: str, provider: str = "aws") -> list[str]:
    if provider not in LIST_MARKERS:
        raise ValueError(f"provedor desconhecido: {provider}")
    resp = target.get(url, note="cloud bucket")
    text = resp.text
    listing = resp.status == 200 and any(marker in text for marker in LIST_MARKERS[provider])
    if not listing:
        store.add_evidence(
            "cloud_bucket_negative",
            f"bucket {provider}: HTTP {resp.status} sem listagem pública",
            {"url": url, "provider": provider, "status": resp.status},
        )
        return []
    evidence_id = store.add_evidence(
        "cloud_bucket",
        f"bucket {provider} lista objetos publicamente (HTTP 200, {len(resp.body)} bytes)",
        {"url": url, "provider": provider, "status": resp.status},
    )
    title = f"Bucket {provider} com listagem pública"
    summary = f"GET {url}: HTTP 200 com assinatura de listagem pública ({provider})."
    finding_id = store.add_finding(
        "cloud_bucket", title, "high", "GET", url, evidence_id, summary, ["SecretRead", "ReadObject"]
    )
    candidate_id = store.add_candidate(
        "cloud_bucket", title, "GET", url, evidence_id,
        "HTTP 200 com <ListBucketResult>/<EnumerationResults>",
        "bucket sem listagem pública", {"url": url, "provider": provider}, status="confirmed",
    )
    store.update_candidate(candidate_id, finding_id=finding_id)
    return [candidate_id]
