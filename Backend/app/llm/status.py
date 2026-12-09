"""Isi GET /api/assistant/status: provider, model, available, effectiveConfig, lastError (tanpa secret)."""

from __future__ import annotations

from typing import Any

from fastapi import Request

from app.core.config import Settings
from app.llm.ollama_client import OllamaProvider
from app.llm.providers import get_provider
from app.llm.state import last_error

Json = dict[str, Any]
PRIVACY = {
    "ollama": "Alert context is processed locally and never leaves this machine.",
    "gemini": "Alert context (lab data only) is sent to Google Gemini API. Ground truth labels are never sent.",
    "none": "AI is off: only template answers are shown. Nothing is sent anywhere.",
}


def effective_config(cfg: Settings) -> Json:
    """Semua nilai env LLM yang berlaku. API key TIDAK ikut (hanya boolean `geminiKeyConfigured`)."""
    return {
        "llmProvider": cfg.llm_provider,
        "ollama": {
            "baseUrl": cfg.ollama_base_url,
            "model": cfg.ollama_model or None,
            "numCtx": cfg.ollama_num_ctx,
            "think": cfg.ollama_think,
            "keepAlive": cfg.ollama_keep_alive,
            "timeoutSec": cfg.ollama_timeout_sec,
            "chatMaxTokens": cfg.ollama_chat_max_tokens,
            "reportMaxTokens": cfg.ollama_report_max_tokens,
        },
        "gemini": {
            "model": cfg.gemini_model or None,
            "keyConfigured": bool(cfg.gemini_api_key.strip()),
            "timeoutSec": cfg.gemini_timeout_sec,
            "rateLimitPerMin": cfg.gemini_rate_limit_per_min,
            "dailyRequestBudget": cfg.gemini_daily_request_budget,
            "quotaCooldownSec": cfg.gemini_quota_cooldown_sec,
            "chatMaxTokens": cfg.gemini_chat_max_tokens,
            "chatThinking": cfg.gemini_chat_thinking or None,
            "reportThinking": cfg.gemini_report_thinking or None,
        },
    }


async def build_status(request: Request, cfg: Settings) -> Json:
    available: bool | None = None
    unavailable_reason: str | None = None
    if cfg.llm_configured:
        provider = get_provider(request, cfg)
        if isinstance(provider, OllamaProvider):
            (
                available,
                unavailable_reason,
            ) = await provider.available()  # cache 30 dtk di provider
        else:
            available = True  # cloud: tidak ada pemeriksaan tanpa memakai kuota
    return {
        "provider": cfg.llm_provider,
        "model": cfg.llm_model,
        "configured": cfg.llm_configured,
        "enabled": cfg.llm_provider != "none",
        "available": available,
        "unavailableReason": unavailable_reason,
        "local": cfg.llm_provider == "ollama",
        "privacy": PRIVACY[cfg.llm_provider],
        "effectiveConfig": effective_config(cfg),
        "lastError": last_error.get(),
    }
