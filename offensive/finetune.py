"""Preparação de dataset de fine-tuning (SFT) para descoberta ofensiva.

Gera exemplos de chat (JSONL `messages`) a partir do catálogo de payloads, das
regras de encadeamento e dos padrões de RAG embutidos. É determinístico e livre
de alvo/segredos; o treino em si fica fora do repositório.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import chain, payloads
from .rag import load_seed
from .store import Store

SYSTEM = (
    "Você é a Dany, agente de avaliação de segurança ofensiva em escopo autorizado. "
    "Responda de forma curta e verificável: classe, oráculo positivo, controle negativo "
    "e passos mínimos. Nunca invente evidência; hipótese não é achado confirmado."
)


def _record(user: str, assistant: str) -> dict[str, Any]:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
            {"role": "assistant", "content": assistant},
        ]
    }


def _digest(messages: list[dict[str, str]]) -> str:
    blob = json.dumps(messages, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def pattern_examples() -> list[dict[str, Any]]:
    out = []
    for record in load_seed():
        user = (
            "Sinais observados: "
            + "; ".join(record["recognition_signals"])
            + ". Qual classe corresponde e como confirmar sem falso positivo?"
        )
        answer = json.dumps(
            {
                "klass": record["klass"],
                "technique": record["technique"],
                "verification_steps": record["verification_steps"],
                "false_positive_controls": record["false_positive_controls"],
                "safe_test_guidance": record["safe_test_guidance"],
            },
            ensure_ascii=False,
        )
        out.append(_record(user, answer))
    return out


def payload_examples() -> list[dict[str, Any]]:
    out = []
    for klass in payloads.classes():
        for context in payloads.contexts(klass):
            items = payloads.generate(klass, context)
            listed = "\n".join(item["payload"] for item in items)
            out.append(_record(
                f"Gere payloads de {klass} para o contexto {context} e diga qual oráculo de resposta usar.",
                listed,
            ))
    return out


def chain_examples() -> list[dict[str, Any]]:
    out = []
    for rule in chain.RULES:
        caps = ", ".join(rule["requires"])
        answer = json.dumps(
            {"chain": rule["id"], "severity": rule["severity"], "impact": rule["impact"]},
            ensure_ascii=False,
        )
        out.append(_record(
            f"Achados confirmados concedem as capacidades [{caps}]. Qual cadeia de impacto isso forma e com que severidade?",
            answer,
        ))
    return out


def campaign_examples(store: Store) -> list[dict[str, Any]]:
    """Exemplos generalizados de achados confirmados (sem caminho, token ou segredo)."""
    out = []
    for finding in store.list_findings():
        caps = ", ".join(finding.get("capabilities", [])) or "nenhuma"
        matching = [r["id"] for r in chain.RULES if set(r["requires"]) <= set(finding.get("capabilities", []))]
        answer = json.dumps(
            {"klass": finding["klass"], "severity": finding["severity"],
             "capabilities": finding.get("capabilities", []), "chains": matching},
            ensure_ascii=False,
        )
        user = (
            f"Um teste confirmou um achado da classe {finding['klass']} com severidade {finding['severity']} "
            f"e capacidades [{caps}]. Quais cadeias de impacto são possíveis?"
        )
        out.append(_record(user, answer))
    return out


def build_examples(campaign: Store | None = None) -> list[dict[str, Any]]:
    examples = pattern_examples() + payload_examples() + chain_examples()
    if campaign is not None:
        examples += campaign_examples(campaign)
    seen: set[str] = set()
    unique = []
    for example in examples:
        digest = _digest(example["messages"])
        if digest in seen:
            continue
        seen.add(digest)
        unique.append(example)
    return unique


def _is_valid(messages: list[dict[str, str]]) -> bool:
    return int(_digest(messages)[:8], 16) % 10 == 0


def build_dataset(out_dir: str | Path, campaign: Store | None = None) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    examples = build_examples(campaign)
    train = [ex for ex in examples if not _is_valid(ex["messages"])]
    valid = [ex for ex in examples if _is_valid(ex["messages"])]
    if not valid and len(train) > 1:
        valid.append(train.pop())
    if not train:
        raise ValueError("dataset sem exemplos de treino")
    hashes: dict[str, str] = {}
    for name, rows in (("train", train), ("valid", valid)):
        target = out / f"{name}.jsonl"
        with target.open("w", encoding="utf-8") as handle:
            for ex in rows:
                handle.write(json.dumps(ex, ensure_ascii=False) + "\n")
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "train": len(train),
        "valid": len(valid),
        "sha256": hashes,
        "sources": ["offensive/data/patterns.json", "offensive/payloads.py", "offensive/chain.py"]
        + (["campaign_findings"] if campaign is not None else []),
        "format": "chat-messages-jsonl",
        "target_free": True,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Config de referência (LoRA); o treino real é executado fora do repo.
    config = {
        "base_model": "substituir-pelo-modelo-local",
        "method": "LoRA SFT",
        "cutoff_len": 2048,
        "learning_rate": 2e-4,
        "epochs": 3,
        "lora_r": 16,
        "lora_alpha": 32,
        "dataset": {"train": "train.jsonl", "valid": "valid.jsonl"},
        "status": "dataset_only",
    }
    (out / "train_config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest
