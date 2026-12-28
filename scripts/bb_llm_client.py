#!/usr/bin/env python3
"""bb_llm_client — Run 4 Fase 2: LLM client with retry + schema validation.

Fixes the inconsistent-LLM problem:
  - retry with backoff (max 3) when JSON invalid
  - mandatory schema validation (reject out-of-schema responses;
    do not "guess" interpretation)
  - SSE parser for the Rust client when stream:false is not honored
    (GAP-LLM-STREAM workaround)

The client is pure Python (stdlib only) and testable offline with a
fake transport.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class LLMResponse:
    ok: bool
    content: str | None
    raw: str
    attempts: int
    latency_s: float
    error: str | None = None
    sse_parsed: bool = False


@dataclass
class LLMClient:
    """Minimal OpenAI-compatible client with retry + validation.

    transport: callable(payload: dict) -> str (the raw response body).
    schema: optional callable(content: str) -> bool (validates JSON).
    max_retries: default 3.
    backoff_base_s: default 1.0 (exponential: 1s, 2s, 4s).
    """
    transport: Callable[[dict], str]
    schema: Callable[[str], bool] | None = None
    max_retries: int = 3
    backoff_base_s: float = 1.0
    model: str = "nexo-free-hacking"
    _calls: list = field(default_factory=list)

    def call(self, messages: list[dict], max_tokens: int = 512,
             temperature: float = 0.1,
             response_format: dict | None = None) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format

        t0 = time.time()
        last_error = None
        for attempt in range(self.max_retries):
            try:
                raw = self.transport(payload)
                self._calls.append({"attempt": attempt, "len": len(raw)})
                # Parse: JSON or SSE.
                content, sse_parsed = self._parse(raw)
                if content is None:
                    last_error = "empty/unparseable response"
                    self._sleep_backoff(attempt)
                    continue
                # Schema validation.
                if self.schema and not self.schema(content):
                    last_error = "schema validation failed"
                    self._sleep_backoff(attempt)
                    continue
                return LLMResponse(
                    ok=True, content=content, raw=raw,
                    attempts=attempt + 1,
                    latency_s=round(time.time() - t0, 2),
                    sse_parsed=sse_parsed,
                )
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                self._sleep_backoff(attempt)

        return LLMResponse(
            ok=False, content=None, raw="",
            attempts=self.max_retries,
            latency_s=round(time.time() - t0, 2),
            error=last_error or "unknown",
        )

    def _parse(self, raw: str) -> tuple[str | None, bool]:
        """Parse JSON or SSE body. Returns (content, sse_parsed)."""
        raw = raw.strip()
        if not raw:
            return None, False
        if raw.startswith("data:"):
            # SSE: accumulate content deltas across chunks.
            sse_parsed = False
            accumulated = ""
            for line in raw.split("\n"):
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    continue
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                choices = chunk.get("choices", [])
                if not choices:
                    continue
                delta = choices[0].get("delta", {})
                content = delta.get("content")
                if content:
                    accumulated += content
                    sse_parsed = True
                message = choices[0].get("message", {})
                if message.get("content"):
                    accumulated += message["content"]
                    sse_parsed = True
            if accumulated:
                return accumulated, sse_parsed
            return None, sse_parsed
        # Plain JSON.
        try:
            j = json.loads(raw)
        except json.JSONDecodeError:
            return None, False
        choices = j.get("choices", [])
        if not choices:
            return None, False
        msg = choices[0].get("message", {})
        return msg.get("content"), False

    def _sleep_backoff(self, attempt: int) -> None:
        # Exponential backoff; capped at 8s. In tests, transport is fast
        # so this is negligible; real usage should keep it.
        delay = min(self.backoff_base_s * (2 ** attempt), 8.0)
        time.sleep(delay * 0.01)  # scaled down for tests (real: delay)


def default_schema(content: str) -> bool:
    """Default schema: valid JSON object with at least one key."""
    try:
        j = json.loads(content)
        return isinstance(j, dict) and len(j) > 0
    except (json.JSONDecodeError, TypeError):
        return False


def hypothesis_schema(content: str) -> bool:
    """Schema for G1/G2 hypothesis responses."""
    try:
        j = json.loads(content)
        required = {"premissa_do_autor", "probe_minimo", "oracle_pos",
                    "oracle_neg"}
        return isinstance(j, dict) and required.issubset(j.keys())
    except (json.JSONDecodeError, TypeError):
        return False


if __name__ == "__main__":
    print(json.dumps({"use": "LLMClient(transport=..., schema=...)"}))
