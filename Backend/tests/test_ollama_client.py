"""OllamaProvider dengan httpx.MockTransport (tanpa jaringan): stream, truncated, structured output, num_ctx."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.llm.base import LLMError, StreamInfo
from app.llm.ollama_client import OllamaProvider
from app.llm.prompts import ChatTurn

TURNS = [ChatTurn("user", "hi")]


def _settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "llm_provider": "ollama",
        "ollama_model": "qwen-test:4b",
        "secret_key": "x" * 40,
    }
    return Settings(**{**base, **kw})


def ndjson(*objs: dict[str, Any]) -> bytes:
    return ("\n".join(json.dumps(o) for o in objs) + "\n").encode()


def chunk(text: str) -> dict[str, Any]:
    return {
        "model": "m",
        "message": {"role": "assistant", "content": text},
        "done": False,
    }


def final(reason: str = "stop") -> dict[str, Any]:
    return {
        "model": "m",
        "message": {"role": "assistant", "content": ""},
        "done": True,
        "done_reason": reason,
        "total_duration": 2_000_000_000,
        "prompt_eval_count": 321,
        "eval_count": 45,
    }


def provider(handler: Any, **kw: Any) -> OllamaProvider:
    return OllamaProvider(_settings(**kw), transport=httpx.MockTransport(handler))


async def collect(p: OllamaProvider, info: StreamInfo | None = None) -> list[str]:
    return [d async for d in p.stream_chat("sys", TURNS, info)]


def test_stream_delta_then_done_and_metrics() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(200, content=ndjson(chunk("Hel"), chunk("lo"), final()))

    info = StreamInfo()
    assert asyncio.run(collect(provider(handler), info)) == ["Hel", "lo"]
    assert (info.finish_reason, info.prompt_tokens, info.output_tokens) == (
        "stop",
        321,
        45,
    )
    assert (
        info.truncated is False
        and info.first_token_sec is not None
        and info.total_sec == 2.0
    )
    opts = seen["options"]
    assert (
        seen["stream"] is True
        and seen["think"] is False
        and seen["keep_alive"] == "10m"
    )
    assert (opts["num_ctx"], opts["num_predict"], opts["temperature"]) == (
        8192,
        900,
        0.2,
    )
    assert seen["messages"][0]["role"] == "system" and seen["messages"][1] == {
        "role": "user",
        "content": "hi",
    }


def test_length_means_truncated() -> None:
    p = provider(
        lambda r: httpx.Response(200, content=ndjson(chunk("a"), final("length")))
    )
    info = StreamInfo()
    asyncio.run(collect(p, info))
    assert info.finish_reason == "length" and info.truncated is True


def test_num_ctx_is_identical_on_every_request() -> None:
    ctxs: list[int] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        ctxs.append(body["options"]["num_ctx"])
        content = (
            ndjson(chunk("x"), final())
            if body["stream"]
            else json.dumps(
                {"message": {"content": "{}"}, "done": True, "done_reason": "stop"}
            ).encode()
        )
        return httpx.Response(200, content=content)

    p = provider(handler)
    asyncio.run(collect(p))
    asyncio.run(p.generate_report("sys", TURNS))
    asyncio.run(p.warm_up())
    assert ctxs == [8192, 8192, 8192]


def test_structured_output_sends_schema_without_server_fields() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(
            200,
            json={
                "message": {"content": '{"ok": 1}'},
                "done": True,
                "done_reason": "stop",
            },
        )

    assert asyncio.run(provider(handler).generate_report("sys", TURNS)) == '{"ok": 1}'
    props = set(seen["format"]["properties"])
    assert (
        not props & {"timeline", "severity", "analystNotes"}
        and "modelLimitations" in props
    )
    assert seen["stream"] is False and seen["options"]["temperature"] == 0.0
    assert seen["options"]["num_predict"] == 1200


def test_empty_stream_is_blocked() -> None:
    p = provider(lambda r: httpx.Response(200, content=ndjson(final())))
    with pytest.raises(LLMError) as ei:
        asyncio.run(collect(p))
    assert ei.value.reason == "blocked"


def test_warm_up_failure_is_only_logged() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    asyncio.run(provider(handler).warm_up())  # tidak boleh melempar
