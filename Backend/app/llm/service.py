"""Orkestrasi asisten: konteks, cache (DB), fallback template (per intent + bahasa), riwayat (DB), stream SSE."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from app.llm.base import SAFE_MESSAGES, LLMError, LLMProvider, StreamInfo
from app.llm.budget import fit_prompt
from app.llm.cache import answers, make_cache_key
from app.llm.context import allowed_ips, prune_context
from app.llm.fallback import template_answer
from app.llm.history import TurnMeta, histories
from app.llm.numfmt import find_decimal_comma
from app.llm.prompts import CANONICAL_QUESTIONS, ChatTurn, build_turns
from app.llm.providers import charge_rate_limit, get_provider  # noqa: F401 - re-export untuk router/test
from app.llm.sanitizer import out_of_scope_ips, strip_trailing_partial_ip
from app.llm.sse_util import chunk_text, done_payload, sse
from app.llm.state import CACHEABLE_INTENTS, last_error

logger = logging.getLogger("idsylox.llm.service")
Json = dict[str, Any]


async def _db(fn: Any, *args: Any, **kw: Any) -> Any:
    """Akses DB di thread (tidak memblokir event loop)."""
    return await asyncio.to_thread(fn, *args, **kw)


async def _save_turn(
    user_id: str,
    alert_id: str | None,
    message: str,
    answer: str,
    meta: TurnMeta,
    regenerate: bool,
) -> None:
    """Riwayat tidak boleh menggagalkan jawaban yang sudah terkirim: gagal simpan hanya dicatat."""
    try:
        await _db(
            histories.add_turn,
            user_id,
            alert_id,
            message,
            answer,
            meta,
            regenerate=regenerate,
        )
    except Exception:
        logger.warning("gagal menyimpan riwayat chat alert=%s", alert_id, exc_info=True)


def _log_decimal_format(
    text: str, intent: str, lang: str, alert_id: str | None
) -> None:
    """Peringatan bila jawaban LLM memakai desimal-koma. HANYA jumlah + intent + lang (isi jawaban tidak
    dicatat); teks TIDAK diubah, karena delta sudah terkirim ke klien."""
    n = len(find_decimal_comma(text))
    if n:
        logger.warning(
            "jawaban LLM memuat %d desimal-koma intent=%s lang=%s alert=%s",
            n,
            intent,
            lang,
            alert_id,
        )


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
    language: str = "en",
) -> AsyncIterator[str]:
    """Hasilkan frame SSE: delta* lalu done, atau error. Fallback template (sesuai intent) bila AI tidak tersedia."""
    reportable = alert is not None

    async def fallback(
        reason: str,
        retry_after: float | None = None,
        daily_budget: bool = False,
    ) -> AsyncIterator[str]:
        text = template_answer(
            store,
            alert_id,
            intent,
            pipeline,
            ctx=context,
            lang=language,
            reason=reason,
            daily_budget=daily_budget,
        )
        for c in chunk_text(text):
            yield sse("delta", {"text": c})
        # Template tidak masuk cache dan tidak menjadi konteks LLM, tetapi tampil di riwayat thread.
        await _save_turn(
            user_id,
            alert_id,
            message,
            text,
            TurnMeta(
                intent=intent,
                lang=language,
                provider=provider.name if provider else None,
                model=provider.model if provider else None,
                fallback=True,
                reason=reason,
            ),
            regenerate,
        )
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

    key = make_cache_key(
        intent=intent,
        ref_id=alert_id,
        lang=language,
        provider=provider.name,
        model=provider.model,
        question=message,
    )
    cacheable = bool(alert_id) and intent in CACHEABLE_INTENTS
    if cacheable and not regenerate:
        hit = await _db(answers.get, key)
        if hit is not None:
            for c in chunk_text(hit.text):
                yield sse("delta", {"text": c})
            await _save_turn(
                user_id,
                alert_id,
                message,
                hit.text,
                TurnMeta(
                    intent=intent,
                    lang=language,
                    provider=provider.name,
                    model=hit.model,
                    cached=True,
                    out_of_scope_ip=hit.out_of_scope_ip,
                ),
                False,
            )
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
        return build_turns(hist, question, c, intent, language)

    # Jawaban yang di-cache dipakai bersama SEMUA akun, jadi dibangun standalone: tanpa riwayat thread dan tanpa
    # teks bebas pengguna. Riwayat hanya dipakai intent lain (free), yang tidak pernah di-cache.
    question = CANONICAL_QUESTIONS[intent] if cacheable else message
    history: list[ChatTurn] = (
        []
        if cacheable
        else await _db(histories.get, user_id, alert_id, provider.max_history_turns)
    )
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
            async for frame in fallback(
                exc.reason, exc.retry_after, exc.detail == "daily_budget"
            ):
                yield frame
        else:  # jawaban parsial: jangan menempelkan template dan jangan disimpan/di-cache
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
    _log_decimal_format(full, intent, language, alert_id)
    await _save_turn(
        user_id,
        alert_id,
        message,
        full,
        TurnMeta(
            intent=intent,
            lang=language,
            provider=provider.name,
            model=provider.model,
            truncated=truncated,
            out_of_scope_ip=bool(stray),
        ),
        regenerate,
    )
    if (
        cacheable and not truncated
    ):  # hanya jawaban LLM yang valid & utuh; Regenerate menimpa
        try:
            await _db(
                answers.put,
                key,
                ref_id=alert_id or "",
                intent=intent,
                provider=provider.name,
                model=provider.model,
                lang=language,
                text=full,
                out_of_scope_ip=bool(stray),
            )
        except Exception:
            logger.warning(
                "gagal menulis cache jawaban alert=%s", alert_id, exc_info=True
            )
    first = (
        f"{info.first_token_sec:.2f}s" if info.first_token_sec is not None else "n/a"
    )
    logger.info(
        "chat selesai alert=%s intent=%s lang=%s provider=%s model=%s latency=%.2fs first_token=%s deltas=%d "
        "chars=%d words=%d finish=%s truncated=%s prompt=%s output=%s thoughts=%s",
        alert_id,
        intent,
        language,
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
