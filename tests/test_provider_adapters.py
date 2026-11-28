"""Mock-only provider adapter contract tests for chat and streaming."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import requests

from learnguard.advisor import (
    configured_assistant_provider,
    configured_assistant_stream_provider,
)

PROVIDER_CONFIG = {
    "openai": {
        "LEARNGUARD_LLM_PROVIDER": "openai",
        "LEARNGUARD_OPENAI_API_KEY": "openai-test-key",
        "LEARNGUARD_OPENAI_MODEL": "openai-test-model",
        "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
        "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
        "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
    },
    "gemini": {
        "LEARNGUARD_LLM_PROVIDER": "gemini",
        "LEARNGUARD_GEMINI_API_KEY": "gemini-test-key",
        "LEARNGUARD_GEMINI_MODEL": "gemini-test-model",
        "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
        "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
        "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
    },
    "claude": {
        "LEARNGUARD_LLM_PROVIDER": "claude",
        "LEARNGUARD_ANTHROPIC_API_KEY": "claude-test-key",
        "LEARNGUARD_CLAUDE_MODEL": "claude-test-model",
        "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
        "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
        "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
    },
    "opensource": {
        "LEARNGUARD_LLM_PROVIDER": "opensource",
        "LEARNGUARD_OPENSOURCE_API_KEY": "local-test-key",
        "LEARNGUARD_OPENSOURCE_MODEL": "local-test-model",
        "LEARNGUARD_OPENSOURCE_BASE_URL": "https://llm.example/v1/",
        "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
        "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
        "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
    },
}

# Per-provider request timeouts after the llm branch merge: OpenAI-compatible
# cloud models keep 30s, Gemini uses a short timeout because transient failures
# are retried, and self-hosted OpenAI-compatible servers get a long timeout.
EXPECTED_TIMEOUT = {"openai": 30, "gemini": 10, "claude": 30, "opensource": 240}
GEMINI_RETRY_ATTEMPTS = 4


class ProviderAdapterTests(unittest.TestCase):
    def _success_payload(self, provider: str) -> dict:
        if provider in {"openai", "opensource"}:
            return {"choices": [{"message": {"content": "Mocked answer"}}]}
        if provider == "gemini":
            return {"candidates": [{"content": {"parts": [{"text": "Mocked answer"}]}}]}
        return {"content": [{"type": "text", "text": "Mocked answer"}]}

    def _expected_url(self, provider: str, streaming: bool = False) -> str:
        if provider == "gemini":
            action = "streamGenerateContent?alt=sse" if streaming else "generateContent"
            return (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-test-model:{action}"
            )
        if provider == "claude":
            return "https://api.anthropic.com/v1/messages"
        base = "https://api.openai.com/v1" if provider == "openai" else "https://llm.example/v1"
        return f"{base}/chat/completions"

    def _assert_auth(self, provider: str, headers: dict) -> None:
        if provider == "gemini":
            self.assertEqual(headers.get("x-goog-api-key"), "gemini-test-key")
            self.assertNotIn("Authorization", headers)
        elif provider == "claude":
            self.assertEqual(headers.get("x-api-key"), "claude-test-key")
            self.assertEqual(headers.get("anthropic-version"), "2023-06-01")
        elif provider == "openai":
            self.assertEqual(headers.get("Authorization"), "Bearer openai-test-key")
        else:
            self.assertEqual(headers.get("Authorization"), "Bearer local-test-key")

    def test_non_streaming_requests_have_provider_specific_auth_payload_and_timeout(self):
        for name, env in PROVIDER_CONFIG.items():
            with self.subTest(provider=name):
                response = Mock()
                response.json.return_value = self._success_payload(name)
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch("learnguard.advisor.requests.post", return_value=response) as post,
                ):
                    provider = configured_assistant_provider()
                    self.assertIsNotNone(provider)
                    self.assertEqual(provider("system prompt", "user prompt"), "Mocked answer")

                response.raise_for_status.assert_called_once_with()
                request = post.call_args
                self.assertEqual(request.args[0], self._expected_url(name))
                kwargs = request.kwargs
                self._assert_auth(name, kwargs["headers"])
                self.assertEqual(kwargs["timeout"], EXPECTED_TIMEOUT[name])
                self.assertNotIn("test-key", request.args[0])
                if name in {"openai", "opensource"}:
                    self.assertEqual(
                        kwargs["json"]["messages"],
                        [
                            {"role": "system", "content": "system prompt"},
                            {"role": "user", "content": "user prompt"},
                        ],
                    )
                    self.assertEqual(
                        kwargs["json"]["model"],
                        env.get("LEARNGUARD_OPENAI_MODEL", env.get("LEARNGUARD_OPENSOURCE_MODEL")),
                    )
                elif name == "gemini":
                    self.assertEqual(
                        kwargs["json"]["systemInstruction"]["parts"][0]["text"],
                        "system prompt",
                    )
                    self.assertEqual(
                        kwargs["json"]["contents"][0]["parts"][0]["text"], "user prompt"
                    )
                else:
                    self.assertEqual(kwargs["json"]["system"], "system prompt")
                    self.assertEqual(
                        kwargs["json"]["messages"], [{"role": "user", "content": "user prompt"}]
                    )

    def _stream_lines(self, provider: str) -> list[bytes]:
        if provider in {"openai", "opensource"}:
            payload = '{"choices":[{"delta":{"content":"Mocked answer"}}]}'
        elif provider == "gemini":
            payload = '{"candidates":[{"content":{"parts":[{"text":"Mocked answer"}]}}]}'
        else:
            payload = '{"type":"content_block_delta","delta":{"text":"Mocked answer"}}'
        return [f"data: {payload}".encode(), b"", b"data: [DONE]", b""]

    def test_streaming_requests_have_matching_auth_payload_and_close_responses(self):
        for name, env in PROVIDER_CONFIG.items():
            with self.subTest(provider=name):
                response = Mock()
                response.iter_lines.return_value = self._stream_lines(name)
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch("learnguard.advisor.requests.post", return_value=response) as post,
                ):
                    provider = configured_assistant_stream_provider()
                    self.assertIsNotNone(provider)
                    self.assertEqual(
                        list(provider("system prompt", "user prompt")), ["Mocked answer"]
                    )

                request = post.call_args
                self.assertEqual(request.args[0], self._expected_url(name, streaming=True))
                self._assert_auth(name, request.kwargs["headers"])
                self.assertEqual(request.kwargs["timeout"], EXPECTED_TIMEOUT[name])
                self.assertTrue(request.kwargs["stream"])
                response.raise_for_status.assert_called_once_with()
                response.close.assert_called_once_with()
                self.assertNotIn("test-key", request.args[0])
                if name in {"openai", "opensource", "claude"}:
                    self.assertTrue(request.kwargs["json"]["stream"])

    def test_http_errors_and_timeouts_propagate_and_never_leak_keys(self):
        for name, env in PROVIDER_CONFIG.items():
            for failure in (
                requests.HTTPError("provider returned 500"),
                requests.Timeout("timeout"),
            ):
                with self.subTest(provider=name, failure=type(failure).__name__):
                    with (
                        patch.dict(os.environ, env, clear=True),
                        patch("learnguard.advisor.requests.post", side_effect=failure) as post,
                    ):
                        provider = configured_assistant_provider()
                        with self.assertRaises(type(failure)):
                            provider("system prompt", "user prompt")
                    # Gemini retries transient timeouts; other providers fail fast.
                    expected_calls = (
                        GEMINI_RETRY_ATTEMPTS
                        if name == "gemini" and isinstance(failure, requests.Timeout)
                        else 1
                    )
                    self.assertEqual(post.call_count, expected_calls)
                    self.assertNotIn("test-key", post.call_args.args[0])

    def test_stream_http_errors_and_timeouts_propagate_and_close_open_responses(self):
        for name, env in PROVIDER_CONFIG.items():
            with self.subTest(provider=name, failure="http"):
                response = Mock()
                response.raise_for_status.side_effect = requests.HTTPError("provider returned 500")
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch("learnguard.advisor.requests.post", return_value=response) as post,
                ):
                    provider = configured_assistant_stream_provider()
                    with self.assertRaises(requests.HTTPError):
                        list(provider("system prompt", "user prompt"))
                post.assert_called_once()
                response.close.assert_called_once_with()
                self.assertNotIn("test-key", post.call_args.args[0])

            with self.subTest(provider=name, failure="timeout"):
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch(
                        "learnguard.advisor.requests.post",
                        side_effect=requests.Timeout("timeout"),
                    ) as post,
                ):
                    provider = configured_assistant_stream_provider()
                    with self.assertRaises(requests.Timeout):
                        list(provider("system prompt", "user prompt"))
                expected_calls = GEMINI_RETRY_ATTEMPTS if name == "gemini" else 1
                self.assertEqual(post.call_count, expected_calls)

    def test_malformed_non_streaming_responses_are_rejected(self):
        malformed = {
            "openai": {"choices": []},
            "gemini": {"candidates": []},
            "claude": {"content": []},
            "opensource": {"choices": []},
        }
        for name, env in PROVIDER_CONFIG.items():
            with self.subTest(provider=name):
                response = Mock()
                response.json.return_value = malformed[name]
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch("learnguard.advisor.requests.post", return_value=response),
                ):
                    provider = configured_assistant_provider()
                    with self.assertRaises(ValueError):
                        provider("system prompt", "user prompt")


if __name__ == "__main__":
    unittest.main()
