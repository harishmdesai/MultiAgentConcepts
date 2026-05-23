from __future__ import annotations

from types import SimpleNamespace

import pytest
from openai import RateLimitError

from agents.llm import OpenAiPipelineLlmClient


def _build_client_with_stubbed_response(error: Exception) -> OpenAiPipelineLlmClient:
    client = OpenAiPipelineLlmClient.__new__(OpenAiPipelineLlmClient)
    client.client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **kwargs: (_ for _ in ()).throw(error)
        )
    )
    client.model = "gpt-5.2"
    client.max_output_tokens = 4000
    return client


def test_json_response_reports_insufficient_quota_clearly() -> None:
    error = RateLimitError(
        "quota exceeded",
        response=SimpleNamespace(request=None, status_code=429, headers={}),
        body={"error": {"code": "insufficient_quota"}},
    )
    client = _build_client_with_stubbed_response(error)

    with pytest.raises(RuntimeError, match="quota is exhausted"):
        client._json_response("instructions", "prompt")


def test_json_response_reports_generic_rate_limit_clearly() -> None:
    error = RateLimitError(
        "rate limit",
        response=SimpleNamespace(request=None, status_code=429, headers={}),
        body={"error": {"code": "rate_limit_exceeded"}},
    )
    client = _build_client_with_stubbed_response(error)

    with pytest.raises(RuntimeError, match="rate limit was reached"):
        client._json_response("instructions", "prompt")
