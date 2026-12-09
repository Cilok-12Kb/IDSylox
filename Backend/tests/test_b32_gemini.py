"""B3.2: Gemini 429 -> satu panggilan + cooldown, retry hanya 5xx/timeout, anggaran harian, AFC mati."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from google.genai import errors

from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.client import GeminiClient, retry_delay_sec
from app.llm.prompts import ChatTurn
from tests.test_llm_client import FakeModels, _resp, _settings

TURNS = [ChatTurn("user", "hi")]


def _quota(delay: str | None = "37s") -> errors.APIError:
    body: dict[str, Any] = {
        "error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}
    }
    if delay:
        body["error"]["details"] = [
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}
        ]
    return errors.ClientError(429, body)


def _client(fm: FakeModels, **kw: Any) -> GeminiClient:
    async def no_sleep(_: float) -> None:
        return None

    c = GeminiClient(_settings(**kw), sleep=no_sleep)
    c._models = lambda: fm  # type: ignore[method-assign]
    return c


def test_429_is_one_call_then_cooldown_without_api() -> None:
    fm = FakeModels([_quota("37s")])
    c = _client(fm, gemini_quota_cooldown_sec=60.0)
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert (
        ei.value.reason == "quota" and ei.value.retry_after == 37.0 and fm.calls == 1
    )  # tanpa retry
    with pytest.raises(LLMError) as ei2:
        asyncio.run(c.generate_report("s", TURNS))
    assert (
        ei2.value.reason == "quota" and fm.calls == 1
    )  # cooldown: TIDAK memanggil API lagi


def test_default_cooldown_when_no_retry_delay_and_parser() -> None:
    assert (
        retry_delay_sec(_quota("37s")) == 37.0 and retry_delay_sec(_quota(None)) is None
    )
    c = _client(FakeModels([_quota(None)]), gemini_quota_cooldown_sec=60.0)
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert ei.value.retry_after == 60.0


def test_stream_429_also_cools_down() -> None:
    fm = FakeModels([_quota("5s")])
    c = _client(fm)

    async def run() -> None:
        _ = [d async for d in c.stream_chat("s", TURNS)]

    with pytest.raises(LLMError) as ei:
        asyncio.run(run())
    assert ei.value.reason == "quota" and fm.calls == 1


def test_5xx_is_retried_but_daily_budget_stops_calls() -> None:
    fm = FakeModels(
        [
            errors.ServerError(
                503, {"error": {"code": 503, "message": "x", "status": "X"}}
            ),
            _resp("{}"),
        ]
    )
    assert (
        asyncio.run(_client(fm).generate_report("s", TURNS)) == "{}" and fm.calls == 2
    )
    small = GeminiClient(
        Settings(
            gemini_api_key="k",
            gemini_model="m",
            llm_provider="gemini",
            gemini_daily_request_budget=1,
            secret_key="x" * 40,
        )
    )
    small._models = lambda: FakeModels([_resp("{}"), _resp("{}")])  # type: ignore[method-assign]
    asyncio.run(small.generate_report("s", TURNS))
    with pytest.raises(LLMError) as ei:
        asyncio.run(small.generate_report("s", TURNS))
    assert ei.value.reason == "quota"


def test_afc_is_disabled_in_requests() -> None:
    seen: list[Any] = []

    class Spy(FakeModels):
        async def generate_content(self, **kw: Any) -> Any:
            seen.append(kw["config"])
            return _resp("{}")

    asyncio.run(_client(Spy([])).generate_report("s", TURNS))
    assert seen[0].automatic_function_calling.disable is True
