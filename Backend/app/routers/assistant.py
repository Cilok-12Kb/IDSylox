"""Asisten incident response: status + chat streaming (SSE). LLM hanya menasihati, tidak mengeksekusi aksi."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.core.config import Settings, get_settings
from app.core.deps import CurrentUser
from app.llm.context import build_alert_context
from app.llm.history import PAGE_DEFAULT, PAGE_MAX, histories
from app.llm.service import charge_rate_limit, chat_stream, get_provider
from app.llm.status import build_status
from app.ml.runtime import runtime
from app.routers.common import Json, Store
from app.schemas.api import AssistantRequest

router = APIRouter(tags=["assistant"])
Cfg = Annotated[Settings, Depends(get_settings)]


@router.get("/assistant/status")
async def assistant_status(_: CurrentUser, request: Request, cfg: Cfg) -> Json:
    """Status asisten (provider, model, available, effectiveConfig, lastError). Tidak pernah memuat API key."""
    return await build_status(request, cfg)


@router.post("/assistant/chat")
async def chat(
    body: AssistantRequest, request: Request, user: CurrentUser, s: Store, cfg: Cfg
) -> StreamingResponse:
    """SSE: event `delta`, lalu `done` (atau `error`). `history` dari klien diabaikan (riwayat di server)."""
    alert: Json | None = None
    context: Json | None = None
    with s.lock:
        if body.alertId:
            alert = next((dict(a) for a in s.alerts if a["id"] == body.alertId), None)
            if alert is None:
                raise HTTPException(
                    status_code=404, detail=f"Alert {body.alertId} not found"
                )
            context = build_alert_context(s, body.alertId, runtime.pipeline)
    provider = get_provider(request, cfg)
    if provider is not None:
        charge_rate_limit(
            user.id, cfg, provider
        )  # sebelum stream dimulai -> 429 sungguhan (gemini saja)
    gen: Any = chat_stream(
        provider=provider,
        block_reason=cfg.assistant_block_reason,
        user_id=user.id,
        alert_id=body.alertId,
        alert=alert,
        context=context,
        message=body.message,
        intent=body.intent,
        regenerate=body.regenerate,
        store=s,
        pipeline=runtime.pipeline,
        language=body.language,
    )
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _message_out(m: Any) -> Json:
    return {
        "id": f"m-{m.id}",
        "seq": m.id,
        "author": m.author,  # "user" | "assistant"
        "content": m.content,
        "timestamp": m.created_at.isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "intent": m.intent,
        "language": m.lang,
        "provider": m.provider,
        "model": m.model,
        "cached": m.cached,
        "fallback": m.fallback,
        "reason": m.reason,
        "truncated": m.truncated,
        "outOfScopeIp": m.out_of_scope_ip,
        "superseded": m.superseded,
    }


@router.get("/assistant/history")
def assistant_history(
    user: CurrentUser,
    alertId: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
    before: Annotated[int | None, Query(ge=1)] = None,
    includeSuperseded: bool = False,
) -> Json:
    """Riwayat thread (user login, alert) untuk ChatView. Hanya milik pengguna sendiri; terlama dulu.

    Paginasi: `before` = `seq` pesan tertua yang sudah dimuat; `hasMore` bila masih ada yang lebih lama.
    Default hanya versi terbaru; `includeSuperseded=true` menyertakan jawaban lama hasil Regenerate.
    """
    rows, more = histories.page(user.id, alertId, limit, before, includeSuperseded)
    return {
        "alertId": alertId,
        "messages": [_message_out(m) for m in rows],
        "hasMore": more,
    }
