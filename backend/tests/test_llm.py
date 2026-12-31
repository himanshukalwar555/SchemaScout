"""Retry tests with a fake Gemini SDK (no quota used)."""

from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors

from app import llm


def api_error(code):
    return errors.APIError(code, {"error": {"code": code, "message": "x", "status": "X"}})


@pytest.fixture
def gemini(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    def build(*outcomes):
        remaining = list(outcomes)

        def generate_content(**kwargs):
            outcome = remaining.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        client = object.__new__(llm.GeminiClient)
        client._client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        return client

    return build


GOOD = SimpleNamespace(
    text='{"sql": "SELECT 1", "reason": ""}',
    usage_metadata=SimpleNamespace(
        prompt_token_count=1000, candidates_token_count=60, thoughts_token_count=40
    ),
)


def test_retries_are_counted(gemini):
    draft, usage = gemini(api_error(503), api_error(503), GOOD).write_sql("q", "")
    assert draft.sql == "SELECT 1"
    assert usage.retries == 2
    assert usage.output_tokens == 100


@pytest.mark.parametrize("error", [httpx2.ReadTimeout("slow"), httpx2.ConnectError("offline")])
def test_network_problems_are_retried(gemini, error):
    _, usage = gemini(error, GOOD).write_sql("q", "")
    assert usage.retries == 1


@pytest.mark.parametrize("error", [api_error(503), httpx2.ReadTimeout("slow")])
def test_gives_up_after_two_retries(gemini, error):
    with pytest.raises(llm.TemporaryLLMError):
        gemini(error, error, error, GOOD).write_sql("q", "")


def test_wrong_key_is_not_retried(gemini):
    with pytest.raises(llm.LLMError) as caught:
        gemini(api_error(400), GOOD).write_sql("q", "")
    assert not isinstance(caught.value, llm.TemporaryLLMError)


def test_unreadable_answer_gives_no_sql(gemini):
    broken = SimpleNamespace(text='{"sql": "SEL', usage_metadata=GOOD.usage_metadata)
    draft, usage = gemini(broken).write_sql("q", "")
    assert draft.sql == ""
    assert usage.input_tokens == 1000


def test_rate_limit_is_not_retried(gemini):
    with pytest.raises(llm.RateLimitError):
        gemini(api_error(429), GOOD).write_sql("q", "")
