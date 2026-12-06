"""WebSocket /api/ws/live: flow/alert mock baru tiap 3-5 detik."""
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
    store = ws.app.state.store
    mi = build_model_info()
    logger.info("ws connected user=%s", user.id)
    try:
        while True:
            await asyncio.sleep(_delay())
            flow, alert = store.emit_live()
            with store.lock:
                data = views.dashboard(store, mi)
            await ws.send_json({"flow": flow, "alert": alert, "data": data})
    except (WebSocketDisconnect, RuntimeError):
        logger.info("ws disconnected user=%s", user.id)
