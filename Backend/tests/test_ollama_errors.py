"""Ollama: model hilang, Ollama mati, timeout, error di tengah stream, antrean/busy, URL non-lokal ditolak."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.ollama_client import OllamaProvider
from tests.test_ollama_client import TURNS, chunk, collect, final, ndjson, provider


def test_model_missing_on_404_and_via_tags() -> None:
    p = provider(
        lambda r: httpx.Response(404, json={"error": "model 'qwen-test:4b' not found"})
    )
    with pytest.raises(LLMError) as ei:
        asyncio.run(collect(p))
    assert ei.value.reason == "model_missing" and "qwen-test" in (ei.value.detail or "")
    tags = provider(
        lambda r: httpx.Response(200, json={"models": [{"name": "other:1b"}]})
    )
    assert asyncio.run(tags.available()) == (False, "model_missing")
    ok = provider(
        lambda r: httpx.Response(200, json={"models": [{"name": "qwen-test:4b"}]})
    )
    assert asyncio.run(ok.available()) == (True, None)


def test_ollama_down_is_local_unavailable() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError) as ei:
        asyncio.run(collect(provider(handler)))
    assert ei.value.reason == "local_unavailable"
    assert asyncio.run(provider(handler).available()) == (False, "local_unavailable")


def test_timeout_and_midstream_error() -> None:
    def slow(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    with pytest.raises(LLMError) as ei:
        asyncio.run(collect(provider(slow)))
    assert ei.value.reason == "timeout"
    mid = provider(
        lambda r: httpx.Response(200, content=ndjson(chunk("a"), {"error": "boom"}))
    )
    got: list[str] = []

    async def run() -> None:
        async for d in mid.stream_chat("s", TURNS):
            got.append(d)

    with pytest.raises(LLMError) as ei2:
        asyncio.run(run())
    assert got == ["a"] and ei2.value.reason == "upstream_error"


def test_one_at_a_time_and_max_two_waiting_then_busy() -> None:
    async def scenario() -> list[str]:
        gate = asyncio.Event()
        state = {"active": 0, "peak": 0}

        async def handler(req: httpx.Request) -> httpx.Response:
            state["active"] += 1
            state["peak"] = max(state["peak"], state["active"])
            await gate.wait()
            state["active"] -= 1
            return httpx.Response(200, content=ndjson(chunk("x"), final()))

        p = provider(handler)
        tasks = [
            asyncio.create_task(collect(p)) for _ in range(3)
        ]  # 1 aktif + 2 menunggu
        await asyncio.sleep(0.05)
        with pytest.raises(LLMError) as ei:
            await collect(p)  # ke-4: busy
        out = [ei.value.reason]
        gate.set()
        await asyncio.gather(*tasks)
        out.append(str(state["peak"]))
        return out

    assert asyncio.run(scenario()) == ["busy", "1"]


def test_non_local_url_is_rejected() -> None:
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        Settings(
            llm_provider="ollama",
            ollama_model="m",
            ollama_base_url="http://192.168.56.1:11434",
            secret_key="x" * 40,
        )
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        Settings(
            llm_provider="ollama",
            ollama_model="m",
            ollama_base_url="http://example.com:11434",
            secret_key="x" * 40,
        )
    bad: Any = Settings.model_construct(ollama_base_url="http://10.0.0.5:11434")
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        OllamaProvider(bad)
    for url in ("http://localhost:11434", "http://127.0.0.1:11434"):
        Settings(
            llm_provider="ollama",
            ollama_model="m",
            ollama_base_url=url,
            secret_key="x" * 40,
        )
