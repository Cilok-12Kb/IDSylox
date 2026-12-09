"""Helper test B4.2: jam palsu, GeminiUsage di DB sementara, GeminiClient dengan SDK dimock."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.client import GeminiClient
from app.llm.prompts import ChatTurn
from app.llm.usage import GeminiUsage
from tests.test_llm_client import FakeModels, _resp

TURNS = [ChatTurn("user", "hi")]
T0 = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)  # 04:00 PST, 09 Des di LA


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw: float) -> None:
        self.now += timedelta(**kw)


def usage_of(engine: Engine, clock: Clock) -> GeminiUsage:
    return GeminiUsage(sessionmaker(bind=engine, expire_on_commit=False), clock)


def settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_api_key": "AIza-test-key-DO-NOT-STORE",
        "gemini_model": "m1",
        "llm_provider": "gemini",
        "secret_key": "x" * 40,
        "gemini_timeout_sec": 0.5,
    }
    return Settings(**{**base, **kw})


def client(usage: GeminiUsage, fm: FakeModels, **kw: Any) -> GeminiClient:
    async def no_sleep(_: float) -> None:
        return None

    c = GeminiClient(settings(**kw), sleep=no_sleep, usage=usage)
    c._models = lambda: fm  # type: ignore[method-assign]
    return c


def call(c: GeminiClient) -> str:
    return asyncio.run(c.generate_report("s", TURNS))


def refused(c: GeminiClient) -> LLMError:
    with pytest.raises(LLMError) as ei:
        call(c)
    return ei.value


def ok(n: int = 50) -> FakeModels:
    return FakeModels([_resp("{}") for _ in range(n)])
