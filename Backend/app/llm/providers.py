"""Pemilihan provider LLM (ollama | gemini) dan rate limit per user (hanya gemini)."""

from __future__ import annotations

from fastapi import HTTPException, Request

from app.core.config import Settings
from app.core.security import RateLimiter
from app.llm.base import LLMProvider
from app.llm.client import GeminiClient
from app.llm.ollama_client import OllamaProvider

limiter = RateLimiter(
    limit=4, window=60.0
)  # `limit` diatur dari Settings; hanya untuk provider gemini


def get_provider(request: Request, settings: Settings) -> LLMProvider | None:
    """Provider aktif, atau None bila asisten nonaktif/belum dikonfigurasi. Cache per konfigurasi."""
    if settings.assistant_block_reason is not None:
        return None
    override = getattr(
        request.app.state, "llm_provider", None
    )  # dipakai test (FakeLLMProvider)
    if override is not None:
        return override  # type: ignore[no-any-return]
    cached = getattr(request.app.state, "llm_client", None)
    key = settings.llm_fingerprint
    if cached is None or cached[0] != key:
        provider: LLMProvider = (
            OllamaProvider(settings)
            if settings.llm_provider == "ollama"
            else GeminiClient(settings)
        )
        cached = (key, provider)
        request.app.state.llm_client = cached
    return cached[1]  # type: ignore[no-any-return]


def charge_rate_limit(
    user_id: str, settings: Settings, provider: LLMProvider | None = None
) -> None:
    """Rate limit per user. Hanya provider cloud (gemini) dibatasi; lokal tidak ada kuota."""
    if provider is not None and provider.is_local:
        return
    limiter.limit = settings.gemini_rate_limit_per_min
    wait = limiter.hit(f"assistant:{user_id}")
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail="Assistant rate limit exceeded",
            headers={"Retry-After": str(int(wait) + 1)},
        )
