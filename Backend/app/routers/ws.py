"""WebSocket /api/ws/live: replay (flow dataset lewat pipeline ASLI) atau mock (B1)."""

from __future__ import annotations

import asyncio
import logging
import random

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core.deps import origin_allowed, user_from_token
from app.core.security import COOKIE_NAME
from app.db.session import get_session_factory
from app.mocks import views
from app.services.model_info import build_model_info

logger = logging.getLogger("idsylox.ws")
router = APIRouter()


def _delay() -> float:
    return random.uniform(3, 5)


@router.websocket("/ws/live")
async def live(ws: WebSocket) -> None:
    settings = get_settings()
    with get_session_factory()() as db:
        user = user_from_token(ws.cookies.get(COOKIE_NAME), settings, db)
    # Browser tidak bisa membaca status HTTP penolakan handshake (selalu code 1006). Karena itu handshake
    # DITERIMA dulu, lalu ditutup dengan code 4401 agar frontend tahu sesi tidak valid (sesuai kontrak).
    # Tidak ada data yang dikirim sebelum sesi terverifikasi.
    await ws.accept()
    origin = ws.headers.get("origin")
    if user is None or (origin is not None and not origin_allowed(origin, settings)):
        await ws.close(code=4401)
        return
    logger.info("ws connected user=%s source=%s", user.id, settings.live_source)
    try:
        if settings.live_source == "replay":
            await _stream_replay(ws)
        else:
            await _stream_mock(ws)
    except (WebSocketDisconnect, RuntimeError):
        logger.info("ws disconnected user=%s", user.id)


async def _stream_replay(ws: WebSocket) -> None:
    """Teruskan event dari ReplayFeeder (satu flow per REPLAY_INTERVAL_SEC)."""
    hub = ws.app.state.hub
    q = hub.subscribe()
    try:
        while True:
            await ws.send_json(await q.get())
    finally:
        hub.unsubscribe(q)


async def _stream_mock(ws: WebSocket) -> None:
    store = ws.app.state.store
    mi = build_model_info()
    while True:
        await asyncio.sleep(_delay())
        flow, alert = store.emit_live()
        with store.lock:
            data = views.dashboard(store, mi)
        await ws.send_json({"flow": flow, "alert": alert, "data": data})
