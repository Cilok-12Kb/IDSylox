"""Helper test B4.3: cache & riwayat chat di DB sementara, jam palsu."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from app.llm.cache import AnswerCache
from app.llm.history import ChatStore

T0 = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)


class Clock:
    def __init__(self, now: datetime = T0) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw: float) -> None:
        self.now += timedelta(**kw)


def cache_of(engine: Engine, clock: Clock | None = None) -> AnswerCache:
    return AnswerCache(sessionmaker(bind=engine, expire_on_commit=False), clock)


def chat_of(engine: Engine, clock: Clock | None = None) -> ChatStore:
    return ChatStore(sessionmaker(bind=engine, expire_on_commit=False), clock)


def put(c: AnswerCache, key: str, text: str = "jawaban", **over: object) -> None:
    args: dict[str, object] = {
        "ref_id": "alert-1",
        "intent": "explain",
        "provider": "fake",
        "model": "m",
        "lang": "en",
        "text": text,
        "out_of_scope_ip": False,
    }
    args.update(over)
    c.put(key, **args)  # type: ignore[arg-type]
