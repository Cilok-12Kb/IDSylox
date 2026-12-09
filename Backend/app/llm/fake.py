"""FakeLLMProvider: provider deterministik untuk test (tanpa jaringan, tanpa SDK)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.llm.base import LLMError, StreamInfo
from app.llm.prompts import SYSTEM_PROMPT, ChatTurn


class FakeLLMProvider:
    """Mengisi `calls` dengan (system, turns) agar test dapat memeriksa apa yang dikirim."""

    def __init__(
        self,
        chunks: list[str] | None = None,
        *,
        fail_before: str | None = None,
        fail_after: str | None = None,
        reports: list[str] | None = None,
        report_error: str | None = None,
        model: str = "fake-model",
        delay: float = 0.0,
        finish_reason: str = "STOP",
        budget: int | None = None,
    ) -> None:
        self.name, self.is_local, self.max_history_turns = "fake", False, 10
        self.system_prompt = SYSTEM_PROMPT
        self._budget = budget
        self.model = model
        self.finish_reason = finish_reason
        self.chunks = chunks if chunks is not None else ["Hello ", "world."]
        self.fail_before, self.fail_after = fail_before, fail_after
        self.reports = list(reports or [])
        self.report_error = report_error
        self.delay = delay
        self.calls: list[tuple[str, list[ChatTurn]]] = []

    async def stream_chat(
        self, system: str, turns: list[ChatTurn], info: StreamInfo | None = None
    ) -> AsyncIterator[str]:
        self.calls.append((system, turns))
        if info is not None:
            info.finish_reason = self.finish_reason
            info.prompt_tokens, info.output_tokens, info.thoughts_tokens = 10, 20, 0
        if self.fail_before:
            raise LLMError(self.fail_before)
        for c in self.chunks:
            if self.delay:
                await asyncio.sleep(self.delay)
            yield c
        if self.fail_after:
            raise LLMError(self.fail_after)

    def fit_budget(self) -> int | None:
        return self._budget

    async def generate_report(self, system: str, turns: list[ChatTurn]) -> str:
        self.calls.append((system, turns))
        if self.report_error:
            raise LLMError(self.report_error)
        if not self.reports:
            raise LLMError("upstream_error")
        return self.reports.pop(0)
