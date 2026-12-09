"""Kontrak provider LLM + kelas error. Tanpa dependensi ke SDK (dipakai FakeLLMProvider di test)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol

from app.llm.prompts import ChatTurn

Reason = Literal[
    "disabled",
    "not_configured",
    "local_unavailable",
    "model_missing",
    "busy",
    "timeout",
    "quota",
    "upstream_error",
    "auth_error",
    "blocked",
    "invalid_output",
]
SAFE_MESSAGES: dict[str, str] = {
    "local_unavailable": "The local LLM (Ollama) is not reachable.",
    "model_missing": "The configured local model is not installed.",
    "busy": "The local LLM is busy with another request.",
    "timeout": "The AI service timed out.",
    "quota": "The AI quota is exhausted; try again later.",
    "upstream_error": "The AI service returned an error.",
    "auth_error": "The AI service rejected the credentials.",
    "blocked": "The AI response was blocked or empty.",
    "invalid_output": "The AI returned an invalid report.",
    "internal": "Unexpected assistant error.",
}


class LLMError(Exception):
    """Error LLM yang aman ditampilkan: `reason` + pesan tetap (tanpa detail upstream/kredensial).

    `retry_after` (detik) dipakai untuk cooldown kuota / antrean penuh. `detail` hanya untuk log (mis. nama model).
    """

    def __init__(
        self, reason: str, retry_after: float | None = None, detail: str | None = None
    ) -> None:
        self.reason = reason
        self.retry_after = retry_after
        self.detail = detail
        super().__init__(SAFE_MESSAGES.get(reason, reason))


@dataclass
class StreamInfo:
    """Metadata satu stream chat (BUKAN isi teks). Diisi provider; dibaca service untuk log & flag `truncated`."""

    finish_reason: str | None = None
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    thoughts_tokens: int | None = None
    first_token_sec: float | None = None
    total_sec: float | None = None

    @property
    def truncated(self) -> bool:
        # Gemini: MAX_TOKENS. Ollama: done_reason "length" (batas num_predict / konteks).
        return self.finish_reason in {"MAX_TOKENS", "length"}


class LLMProvider(Protocol):
    name: str  # "ollama" | "gemini" | "fake"
    model: str
    is_local: bool
    max_history_turns: int
    system_prompt: str

    def stream_chat(
        self, system: str, turns: list[ChatTurn], info: StreamInfo | None = None
    ) -> AsyncIterator[str]:
        """Delta teks. Raise LLMError bila gagal."""
        ...

    async def generate_report(self, system: str, turns: list[ChatTurn]) -> str:
        """Teks JSON sesuai skema LLMReport. Raise LLMError bila gagal."""
        ...

    def fit_budget(self) -> int | None:
        """Batas token prompt (untuk pemangkasan konteks) atau None bila tidak dibatasi."""
        ...
