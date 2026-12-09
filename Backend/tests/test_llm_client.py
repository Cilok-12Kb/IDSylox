"""GeminiClient dengan SDK google-genai dimock (tanpa jaringan): retry, auth, timeout, blocked, kebocoran key."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors

from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.client import MAX_RETRIES, GeminiClient, check_response, classify
from app.llm.prompts import ChatTurn

SECRET = "AIza-super-secret-key-0000"
TURNS = [ChatTurn("user", "hi")]


def _settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_api_key": SECRET,
        "gemini_model": "fake-model",
        "gemini_enabled": True,
        "gemini_timeout_sec": 0.2,
        "secret_key": "x" * 40,
    }
    return Settings(**{**base, **kw})


def _api_error(code: int, msg: str = "boom") -> errors.APIError:
    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": msg, "status": "X"}})


def _resp(text: str | None, finish: str = "STOP", block: str | None = None) -> Any:
    cand = SimpleNamespace(finish_reason=SimpleNamespace(name=finish))
    fb = SimpleNamespace(block_reason=block) if block else None
    usage = SimpleNamespace(
        prompt_token_count=100, candidates_token_count=20, thoughts_token_count=5
    )
    return SimpleNamespace(
        text=text, candidates=[cand], prompt_feedback=fb, usage_metadata=usage
    )


class FakeModels:
    def __init__(self, script: list[Any]) -> None:
        self.script, self.calls = list(script), 0

    async def generate_content(self, **_: Any) -> Any:
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        if item == "hang":
            await asyncio.sleep(5)
        return item

    async def generate_content_stream(self, **_: Any) -> Any:
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item

        async def gen() -> Any:
            for chunk in item:
                if isinstance(chunk, BaseException):
                    raise chunk
                yield chunk

        return gen()


def _client(script: list[Any]) -> tuple[GeminiClient, FakeModels, list[float]]:
    sleeps: list[float] = []

    async def fake_sleep(s: float) -> None:
        sleeps.append(s)

    c = GeminiClient(_settings(), sleep=fake_sleep)
    fm = FakeModels(script)
    c._models = lambda: fm  # type: ignore[method-assign]
    return c, fm, sleeps


async def _collect(c: GeminiClient) -> list[str]:
    return [d async for d in c.stream_chat("sys", TURNS)]


def test_classify() -> None:
    assert classify(_api_error(401)) == ("auth_error", False)
    assert classify(_api_error(403)) == ("auth_error", False)
    assert classify(_api_error(400, "API key not valid")) == ("auth_error", False)
    assert classify(_api_error(503)) == ("upstream_error", True)
    assert classify(_api_error(429)) == ("quota", False)  # kuota: tidak di-retry
    assert classify(_api_error(500)) == ("upstream_error", True)
    assert classify(_api_error(404)) == ("upstream_error", False)
    assert classify(TimeoutError()) == ("timeout", True)


def test_5xx_retried_at_most_twice_then_upstream_error() -> None:
    c, fm, sleeps = _client([_api_error(503)] * 5)
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert (
        ei.value.reason == "upstream_error"
        and fm.calls == MAX_RETRIES + 1 == 3
        and len(sleeps) == 2
    )
    assert sleeps[0] < sleeps[1]  # backoff naik


def test_transient_then_success() -> None:
    c, fm, _ = _client([_api_error(503), _resp('{"ok": 1}')])
    assert asyncio.run(c.generate_report("s", TURNS)) == '{"ok": 1}' and fm.calls == 2


@pytest.mark.parametrize("code", [401, 403])
def test_auth_error_not_retried(code: int) -> None:
    c, fm, sleeps = _client([_api_error(code, "denied"), _resp("x")])
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert ei.value.reason == "auth_error" and fm.calls == 1 and not sleeps


def test_timeout_reason() -> None:
    c, fm, _ = _client(["hang", "hang", "hang"])
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert ei.value.reason == "timeout" and fm.calls == 3


def test_key_never_in_error_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    c, _, _ = _client([_api_error(500, f"leaked {SECRET}")] * 3)
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert SECRET not in str(ei.value) and SECRET not in caplog.text
    assert "leaked" not in caplog.text  # pesan upstream tidak dilog sama sekali


def test_stream_deltas_and_error_before_first_delta_is_retried() -> None:
    chunks = [_resp("Hel"), _resp("lo", finish="STOP")]
    c, fm, _ = _client([_api_error(503), chunks])
    assert asyncio.run(_collect(c)) == ["Hel", "lo"] and fm.calls == 2


def test_stream_error_after_delta_is_not_retried() -> None:
    c, fm, _ = _client([[_resp("part"), _api_error(503)], [_resp("dup")]])
    got: list[str] = []

    async def run() -> None:
        async for d in c.stream_chat("s", TURNS):
            got.append(d)

    with pytest.raises(LLMError) as ei:
        asyncio.run(run())
    assert got == ["part"] and ei.value.reason == "upstream_error" and fm.calls == 1


def test_stream_max_tokens_after_text_is_normal_but_safety_is_blocked() -> None:
    c, _, _ = _client([[_resp("cut", finish="MAX_TOKENS")]])
    assert asyncio.run(_collect(c)) == ["cut"]
    c2, _, _ = _client([[_resp("x", finish="SAFETY")]])
    with pytest.raises(LLMError) as ei:
        asyncio.run(_collect(c2))
    assert ei.value.reason == "blocked"


def test_stream_empty_is_blocked() -> None:
    c, _, _ = _client([[_resp(None)]])
    with pytest.raises(LLMError) as ei:
        asyncio.run(_collect(c))
    assert ei.value.reason == "blocked"


def test_check_response_blocked_cases() -> None:
    assert check_response(_resp("ok")) == "ok"
    for bad in (
        _resp("x", block="SAFETY"),
        _resp("x", finish="SAFETY"),
        _resp("x", finish="PROHIBITED_CONTENT"),
        _resp("   "),
        _resp(None),
        SimpleNamespace(text="x", candidates=[], prompt_feedback=None),
    ):
        with pytest.raises(LLMError) as ei:
            check_response(bad)
        assert ei.value.reason == "blocked"


def test_report_blocked_response_has_no_retry() -> None:
    c, fm, _ = _client([_resp("x", finish="SAFETY"), _resp("ok")])
    with pytest.raises(LLMError) as ei:
        asyncio.run(c.generate_report("s", TURNS))
    assert ei.value.reason == "blocked" and fm.calls == 1


def test_stream_reports_finish_reason_usage_and_truncation() -> None:
    from app.llm.base import StreamInfo

    c, _, _ = _client([[_resp("a"), _resp("b", finish="MAX_TOKENS")]])
    info = StreamInfo()

    async def run() -> list[str]:
        return [d async for d in c.stream_chat("s", TURNS, info)]

    assert asyncio.run(run()) == ["a", "b"]
    assert info.finish_reason == "MAX_TOKENS" and info.truncated is True
    assert (info.prompt_tokens, info.output_tokens, info.thoughts_tokens) == (
        100,
        20,
        5,
    )
    c2, _, _ = _client([[_resp("a", finish="STOP")]])
    info2 = StreamInfo()

    async def run2() -> None:
        _ = [d async for d in c2.stream_chat("s", TURNS, info2)]

    asyncio.run(run2())
    assert info2.truncated is False


def test_thinking_level_is_sent_and_empty_means_not_sent() -> None:
    s = _settings(gemini_chat_thinking="low", gemini_report_thinking="")
    seen: list[Any] = []

    class Spy(FakeModels):
        async def generate_content(self, **kw: Any) -> Any:
            seen.append(kw["config"])
            return _resp("{}")

        async def generate_content_stream(self, **kw: Any) -> Any:
            seen.append(kw["config"])
            return await super().generate_content_stream(**kw)

    c = GeminiClient(s)
    c._models = lambda: Spy([[_resp("a")]])  # type: ignore[method-assign]
    asyncio.run(c.generate_report("s", TURNS))
    asyncio.run(_collect(c))
    report_cfg, chat_cfg = seen
    assert report_cfg.thinking_config is None
    assert chat_cfg.thinking_config.thinking_level.name == "LOW"


def test_generation_params_come_from_settings() -> None:
    s = _settings(
        gemini_chat_temperature=0.2,
        gemini_report_temperature=0.0,
        gemini_chat_max_tokens=1500,
        gemini_report_max_tokens=2000,
    )
    seen: list[Any] = []

    class Spy(FakeModels):
        async def generate_content(self, **kw: Any) -> Any:
            seen.append(kw["config"])
            return _resp("{}")

        async def generate_content_stream(self, **kw: Any) -> Any:
            seen.append(kw["config"])
            return await super().generate_content_stream(**kw)

    c = GeminiClient(s)
    c._models = lambda: Spy([[_resp("a")]])  # type: ignore[method-assign]
    asyncio.run(c.generate_report("s", TURNS))
    asyncio.run(_collect(c))
    report_cfg, chat_cfg = seen
    assert report_cfg.temperature == 0.0 and report_cfg.max_output_tokens == 2000
    assert (
        report_cfg.response_mime_type == "application/json"
        and report_cfg.response_schema is not None
    )
    assert chat_cfg.temperature == 0.2 and chat_cfg.max_output_tokens == 1500
