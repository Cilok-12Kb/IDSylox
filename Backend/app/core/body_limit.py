"""Middleware ASGI: batasi ukuran body untuk path tertentu (413). Tidak bergantung pada Content-Length."""

from __future__ import annotations

import json
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

DETAIL = "Request body too large"


class BodyLimitMiddleware:
    def __init__(
        self, app: ASGIApp, limit_bytes: int, path_prefixes: tuple[str, ...]
    ) -> None:
        self.app, self.limit, self.prefixes = app, limit_bytes, path_prefixes

    async def _reject(self, send: Send) -> None:
        body = json.dumps({"detail": DETAIL}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(self.prefixes):
            await self.app(scope, receive, send)
            return
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > self.limit:
            await self._reject(send)
            return
        # Baca body (maks limit+1) agar kasus chunked tanpa Content-Length juga tertangkap.
        chunks: list[Message] = []
        total = 0
        while True:
            msg: Any = await receive()
            if msg["type"] != "http.request":  # disconnect
                await self.app(scope, receive, send)
                return
            chunks.append(msg)
            total += len(msg.get("body", b""))
            if total > self.limit:
                await self._reject(send)
                return
            if not msg.get("more_body", False):
                break
        it = iter(chunks)

        async def replay() -> Message:
            try:
                return next(it)
            except StopIteration:
                return await receive()

        await self.app(scope, replay, send)
