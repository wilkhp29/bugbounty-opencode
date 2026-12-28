#!/usr/bin/env python3
"""Tests for bb_llm_client — Run 4 Fase 2 (>=6 tests + acceptance)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_llm_client import (LLMClient, LLMResponse, default_schema,
                           hypothesis_schema)


def fake_transport(responses: list[str]):
    """Return a transport that yields the given responses in order."""
    calls = {"n": 0}

    def transport(payload):
        idx = min(calls["n"], len(responses) - 1)
        calls["n"] += 1
        return responses[idx]

    return transport


class TestLLMClient(unittest.TestCase):
    def test_valid_json_first_try(self):
        client = LLMClient(transport=fake_transport(
            [json.dumps({"choices": [{"message": {"content":
             json.dumps({"ready": True})}}]})]))
        out = client.call([{"role": "user", "content": "hi"}])
        self.assertTrue(out.ok)
        self.assertEqual(out.attempts, 1)
        self.assertFalse(out.sse_parsed)

    def test_retry_on_invalid_json(self):
        client = LLMClient(
            transport=fake_transport(["not json", "also not",
                                      json.dumps({"choices": [{"message":
                                      {"content": "{\"ok\":1}"}}]})]),
            backoff_base_s=0.01)
        out = client.call([{"role": "user", "content": "x"}])
        self.assertTrue(out.ok)
        self.assertEqual(out.attempts, 3)

    def test_schema_validation_rejects(self):
        def strict(content):
            j = json.loads(content)
            return "required_field" in j

        client = LLMClient(
            transport=fake_transport([
                json.dumps({"choices": [{"message": {"content":
                 json.dumps({"no_required": 1})}}]}),
                json.dumps({"choices": [{"message": {"content":
                 json.dumps({"required_field": 2})}}]}),
            ]),
            schema=strict, backoff_base_s=0.01)
        out = client.call([{"role": "user", "content": "x"}])
        self.assertTrue(out.ok)
        self.assertEqual(out.attempts, 2)

    def test_sse_parsed(self):
        sse = ("\n".join([
            'data: {"choices":[{"delta":{"content":"{\\"a\\":"}}]}',
            'data: {"choices":[{"delta":{"content":"1}"}}]}',
            'data: [DONE]',
        ]))
        client = LLMClient(transport=fake_transport([sse]))
        out = client.call([{"role": "user", "content": "x"}])
        self.assertTrue(out.ok)
        self.assertTrue(out.sse_parsed)
        self.assertEqual(out.content, '{"a":1}')

    def test_max_retries_exhausted(self):
        client = LLMClient(transport=fake_transport(["bad"] * 5),
                           backoff_base_s=0.01)
        out = client.call([{"role": "user", "content": "x"}])
        self.assertFalse(out.ok)
        self.assertEqual(out.attempts, 3)
        self.assertIsNotNone(out.error)

    def test_default_schema(self):
        self.assertTrue(default_schema('{"a":1}'))
        self.assertFalse(default_schema("not json"))
        self.assertFalse(default_schema("[]"))
        self.assertFalse(default_schema("{}"))

    def test_hypothesis_schema(self):
        good = json.dumps({"premissa_do_autor": "x", "probe_minimo": "p",
                           "oracle_pos": "o+", "oracle_neg": "o-"})
        self.assertTrue(hypothesis_schema(good))
        self.assertFalse(hypothesis_schema(json.dumps({"only": 1})))

    def test_acceptance_5_calls(self):
        """Acceptance: 5 consecutive calls, >=4 valid JSON."""
        responses = [
            json.dumps({"choices": [{"message": {"content":
             json.dumps({"ready": True, "call": i})}}]})
            for i in range(5)
        ]
        # Make call 3 invalid to test retry.
        responses[3] = "invalid json"
        client = LLMClient(transport=fake_transport(responses),
                           backoff_base_s=0.01)
        valid = 0
        for i in range(5):
            out = client.call([{"role": "user", "content": f"call {i}"}])
            if out.ok:
                valid += 1
        self.assertGreaterEqual(valid, 4)


if __name__ == "__main__":
    unittest.main()
