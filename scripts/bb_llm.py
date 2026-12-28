#!/usr/bin/env python3
"""Strict, bounded OpenAI-compatible client for decision loops.

Run 12 hardening:
- explicit served-model allow-list/pin: unexpected model or mid-session
  drift fails closed (no silent backend swap);
- bounded attempts + bounded per-attempt timeout + circuit breaker;
- response JSON extraction tolerant of markdown fences, strict schema kept;
- durable call ledger with usage/cost fields when the provider returns them.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class LLMError(RuntimeError):
    pass


class BBLLM:
    def __init__(self, state_dir, *, base_url=None, api_key=None, timeout=30,
                 opener=None, sleep=time.sleep, max_attempts=2,
                 backoff_base=0.25, allowed_models=None,
                 reject_model_drift=True, circuit_breaker_failures=5,
                 circuit_cooldown_s=60):
        self.state_dir = Path(state_dir)
        self.base_url = (base_url or os.getenv("DANY_LLM_BASE_URL") or
                         "http://127.0.0.1:20128/v1").rstrip("/")
        self.api_key = (api_key if api_key is not None else
                        os.getenv("BB_LLM_API_KEY") or
                        os.getenv("DANY_LLM_API_KEY"))
        if not self.api_key:
            # Read configured key in-process; never log or serialize it.
            config = Path.home() / ".config/opencode/opencode.json"
            try:
                cfg = json.loads(config.read_text())
                self.api_key = (cfg.get("provider", {}).get("9router", {})
                                .get("options", {}).get("apiKey"))
            except (OSError, ValueError, TypeError):
                self.api_key = None
        self.model = os.getenv("BB_LLM_MODEL", "nexo-free-hacking")
        self.timeout = timeout
        self.max_attempts = max(1, int(max_attempts))
        self.backoff_base = backoff_base
        self.opener = opener or urllib.request.urlopen
        self.sleep = sleep
        env_allow = os.getenv("BB_LLM_ALLOWED_MODELS", "").strip()
        if allowed_models is None:
            allowed_models = {m.strip() for m in env_allow.split(",")
                              if m.strip()} or None
        elif isinstance(allowed_models, str):
            allowed_models = {allowed_models}
        self.allowed_models = set(allowed_models) if allowed_models else None
        self.reject_model_drift = reject_model_drift
        self.served_model = None
        self.model_drift: list[str] = []
        self.consecutive_failures = 0
        self.circuit_breaker_failures = circuit_breaker_failures
        self.circuit_cooldown_s = circuit_cooldown_s
        self.circuit_open_until = 0.0
        self.usage_events: list[dict] = []

    @staticmethod
    def _content(payload: bytes) -> dict[str, Any]:
        text = payload.decode("utf-8", errors="replace").strip()
        if text.startswith("data:") or "\ndata:" in text:
            chunks = []
            model = None
            usage = None
            for line in text.splitlines():
                if not line.startswith("data:"):
                    continue
                part = line[5:].strip()
                if part == "[DONE]":
                    continue
                try:
                    item = json.loads(part)
                except json.JSONDecodeError:
                    continue
                if item.get("model"):
                    model = item["model"]
                if item.get("usage"):
                    usage = item["usage"]
                choices = item.get("choices", [])
                if choices:
                    delta = choices[0].get("delta", {}).get("content")
                    full = choices[0].get("message", {}).get("content")
                    if delta:
                        chunks.append(delta)
                    elif full:
                        chunks.append(full)
            result = "".join(chunks)
            if not result:
                raise LLMError("empty SSE completion")
            out = {"model": model,
                   "choices": [{"message": {"content": result}}]}
            if usage is not None:
                out["usage"] = usage
            return out
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError("invalid JSON completion") from exc

    @staticmethod
    def _extract_json(content: str) -> Any:
        content = content.strip()
        if content.startswith("```"):
            lines = content.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            content = "\n".join(lines).strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                try:
                    return json.loads(content[start:end + 1])
                except json.JSONDecodeError:
                    pass
            raise

    @staticmethod
    def validate(value):
        required = {"g1", "g2", "reasoning_trace"}
        if not isinstance(value, dict) or set(value) != required:
            raise LLMError("response schema keys invalid")
        g1 = value["g1"]
        g2 = value["g2"]
        if not isinstance(g1, list) or not g1 or not isinstance(g2, dict):
            raise LLMError("response schema types invalid")
        for h in g1:
            if not isinstance(h, dict) or set(h) != {
                    "premissa_do_autor", "oracle_pos", "oracle_neg",
                    "impacto", "reasoning_trace", "probe_minimo"}:
                raise LLMError("G1 schema invalid")
            if not all(isinstance(h[k], str) and h[k].strip()
                       for k in ("premissa_do_autor", "oracle_pos",
                                 "oracle_neg", "reasoning_trace",
                                 "probe_minimo")):
                raise LLMError("G1 text field invalid")
            if not isinstance(h["impacto"], (int, str)):
                raise LLMError("G1 impact invalid")
        if set(g2) != {"intencao", "invariante", "gap"} or not all(
                isinstance(g2[k], str) and g2[k].strip() for k in g2):
            raise LLMError("G2 schema invalid")
        if (not isinstance(value["reasoning_trace"], str)
                or not value["reasoning_trace"].strip()):
            raise LLMError("reasoning trace required")
        return value

    def _log_call(self, *, attempt, status, started, served, error_type,
                  usage, cost_usd, error_message=None):
        row = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "attempt": attempt,
            "status": status,
            "duration_ms": round((time.time() - started) * 1000),
            "model_configured": self.model,
            "model_served": served,
            "error_type": error_type,
            "usage": usage,
            "cost_usd": cost_usd,
        }
        if error_message:
            row["error_message"] = str(error_message)[:200]
        path = self.state_dir / "llm-calls.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        try:
            path.chmod(0o600)
        except OSError:
            pass

    def _check_model(self, served):
        if not served:
            return
        if self.allowed_models and served not in self.allowed_models:
            raise LLMError(f"served model not allowed: {served}")
        if self.served_model is None:
            self.served_model = served
        elif served != self.served_model:
            self.model_drift.append(served)
            if self.reject_model_drift:
                raise LLMError(
                    f"served model drift: {self.served_model} -> {served}")

    def complete(self, messages):
        now = time.time()
        if self.circuit_open_until and now < self.circuit_open_until:
            self._log_call(attempt=0, status="circuit_open",
                           started=now, served=None,
                           error_type="CircuitOpen", usage=None,
                           cost_usd=None)
            raise LLMError("provider circuit breaker is open")
        request = {"model": self.model, "messages": messages,
                   "temperature": 0.1, "max_tokens": 800, "stream": False}
        last = None
        fatal = False
        attempt = 0
        for attempt in range(1, self.max_attempts + 1):
            started = time.time()
            status = "error"
            served = None
            usage = None
            cost_usd = None
            try:
                data = json.dumps(request).encode()
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                }
                if self.api_key:
                    headers["Authorization"] = "Bearer " + self.api_key
                req = urllib.request.Request(
                    self.base_url + "/chat/completions", data=data,
                    headers=headers, method="POST")
                with self.opener(req, timeout=self.timeout) as response:
                    raw = response.read(2_000_000)
                    status_code = response.status
                if not 200 <= status_code < 300:
                    raise LLMError(f"provider HTTP {status_code}")
                payload = self._content(raw)
                served = payload.get("model")
                usage = payload.get("usage")
                if isinstance(usage, dict):
                    cost_usd = (payload.get("cost")
                                or usage.get("cost")
                                or usage.get("total_cost"))
                # Model check happens before schema acceptance; drift fails closed.
                self._check_model(served)
                content = (payload.get("choices", [{}])[0]
                           .get("message", {}).get("content"))
                if not isinstance(content, str):
                    raise LLMError("completion content missing")
                value = self.validate(self._extract_json(content))
                status = "ok"
                self.consecutive_failures = 0
                if isinstance(usage, dict):
                    self.usage_events.append(usage)
                return value
            except Exception as exc:
                last = exc
                msg = str(exc)
                if isinstance(exc, LLMError) and (
                        "served model" in msg or "circuit" in msg):
                    fatal = True
                self.consecutive_failures += 1
                if (self.circuit_breaker_failures and
                        self.consecutive_failures >= self.circuit_breaker_failures):
                    self.circuit_open_until = time.time() + self.circuit_cooldown_s
                if not fatal and attempt < self.max_attempts:
                    self.sleep(self.backoff_base * (2 ** (attempt - 1)))
            finally:
                self._log_call(attempt=attempt, status=status,
                               started=started, served=served,
                               error_type=(type(last).__name__
                                           if status != "ok" and last else None),
                               usage=usage, cost_usd=cost_usd,
                               error_message=(str(last)
                                              if status != "ok" and last else None))
            if fatal:
                break
        if fatal:
            raise last
        raise LLMError(
            f"LLM failed after {self.max_attempts} attempt(s)") from last
