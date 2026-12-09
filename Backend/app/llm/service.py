"""Orkestrasi asisten: konteks, cache, fallback template (per intent), dan stream SSE."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from app.llm.base import SAFE_MESSAGES, LLMError, LLMProvider, StreamInfo
from app.llm.budget import fit_prompt
from app.llm.context import allowed_ips, prune_context
from app.llm.fallback import template_answer
from app.llm.history import histories
from app.llm.prompts import ChatTurn, build_turns
from app.llm.providers import charge_rate_limit, get_provider  # noqa: F401 - re-export untuk router/test
from app.llm.sanitizer import out_of_scope_ips, strip_trailing_partial_ip
from app.llm.sse_util import chunk_text, done_payload, sse
from app.llm.state import CACHEABLE_INTENTS, answers, last_error

logger = logging.getLogger("idsylox.llm.service")
Json = dict[str, Any]


async def chat_stream(
    *,
    provider: LLMProvider | None,
    block_reason: str | None,
    user_id: str,
    alert_id: str | None,
    alert: Json | None,
    context: Json | None,
    message: str,
    intent: str = "free",
    regenerate: bool = False,
    store: Any = None,
    pipeline: Any = None,
) -> AsyncIterator[str]:
    """Hasilkan frame SSE: delta* lalu done, atau error. Fallback template (sesuai intent) bila AI tidak tersedia."""
    reportable = alert is not None

    async def fallback(
        reason: str, retry_after: float | None = None
    ) -> AsyncIterator[str]:
        text = template_answer(store, alert_id, intent, pipeline, ctx=context)
        for c in chunk_text(text):
            yield sse("delta", {"text": c})
        yield sse(
            "done",
            done_payload(
                fallback=True,
                reason=reason,
                reportable=reportable,
                retryAfter=retry_after,
                provider=provider.name if provider else None,
            ),
        )

    if provider is None:
        async for frame in fallback(block_reason or "not_configured"):
            yield frame
        return

    key = (alert_id or "", intent, provider.name, provider.model)
    if alert_id and intent in CACHEABLE_INTENTS and not regenerate:
        hit = answers.get(key)
        if hit is not None:
            for c in chunk_text(hit.text):
                yield sse("delta", {"text": c})
            yield sse(
                "done",
                done_payload(
                    reportable=reportable,
                    model=hit.model,
                    provider=provider.name,
                    local=provider.is_local,
                    outOfScopeIpDetected=hit.out_of_scope_ip,
                    cached=True,
                ),
            )
            return

    def build(hist: list[ChatTurn], level: int) -> list[ChatTurn]:
        c = (
            prune_context(context, level)
            if (context is not None and level)
            else context
        )
        return build_turns(hist, message, c, intent)

    history = histories.get(user_id, alert_id, provider.max_history_turns)
    turns, steps = fit_prompt(
        provider.system_prompt, build, history, provider.fit_budget()
    )
    if steps:
        logger.warning(
            "konteks dipangkas agar muat num_ctx: %s alert=%s",
            ", ".join(steps),
            alert_id,
        )

    started = time.monotonic()
    parts: list[str] = []
    info = StreamInfo()
    try:
        async for delta in provider.stream_chat(provider.system_prompt, turns, info):
            parts.append(delta)
            yield sse("delta", {"text": delta})
    except LLMError as exc:
        logger.warning(
            "chat gagal alert=%s reason=%s deltas=%d", alert_id, exc.reason, len(parts)
        )
        last_error.set(exc.reason, exc.retry_after)
        if not parts:
            async for frame in fallback(exc.reason, exc.retry_after):
                yield frame
        else:  # jawaban parsial: jangan menempelkan template
            yield sse(
                "error",
                {
                    "code": exc.reason,
                    "message": SAFE_MESSAGES.get(exc.reason, str(exc)),
                },
            )
        return
    except (
        asyncio.CancelledError
    ):  # tombol Stop: giliran yang belum selesai tidak disimpan
        logger.info("chat dibatalkan klien alert=%s", alert_id)
        raise
    except Exception:
        logger.exception("chat error internal alert=%s", alert_id)
        yield sse("error", {"code": "internal", "message": SAFE_MESSAGES["internal"]})
        return

    last_error.clear()
    full = "".join(parts)
    histories.add_turn(user_id, alert_id, message, full)
    truncated = info.truncated
    stray: list[str] = []
    if not truncated:  # respons terpotong: guard IP DILEWATI (IP di ujung bisa terputus -> alarm palsu)
        allowed = allowed_ips(context) if context else set()
        stray = out_of_scope_ips(strip_trailing_partial_ip(full), allowed)
        if stray:
            logger.warning(
                "chat: %d IP di luar lingkup lab/konteks terdeteksi alert=%s",
                len(stray),
                alert_id,
            )
        if alert_id:  # truncated tidak di-cache
            answers.put(key, full, provider.model, bool(stray))
    first = (
        f"{info.first_token_sec:.2f}s" if info.first_token_sec is not None else "n/a"
    )
    logger.info(
        "chat selesai alert=%s intent=%s provider=%s model=%s latency=%.2fs first_token=%s deltas=%d "
        "chars=%d words=%d finish=%s truncated=%s prompt=%s output=%s thoughts=%s",
        alert_id,
        intent,
        provider.name,
        provider.model,
        time.monotonic() - started,
        first,
        len(parts),
        len(full),
        len(full.split()),
        info.finish_reason,
        truncated,
        info.prompt_tokens,
        info.output_tokens,
        info.thoughts_tokens,
    )
    yield sse(
        "done",
        done_payload(
            reportable=reportable,
            model=provider.model,
            provider=provider.name,
            local=provider.is_local,
            outOfScopeIpDetected=bool(stray),
            truncated=truncated,
        ),
    )
