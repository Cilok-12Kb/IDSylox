"""Riwayat chat di DB (tabel chat_messages): satu thread per (user_id, ref alert/insiden).

- Pesan pengguna dan jawaban asisten disimpan berpasangan dalam satu transaksi (author user/assistant), beserta
  intent, lang, provider, model, cached/fallback + reason.
- Konteks untuk LLM = N giliran terakhir yang berasal dari jawaban LLM sungguhan (bukan template/fallback dan bukan
  cache), dengan batas yang sama seperti sebelumnya (`provider.max_history_turns`; pemangkasan num_ctx tetap di
  fit_prompt). Konteks tidak diperbesar.
- Thread hanya terbaca oleh pemiliknya (filter user_id). Ref alert/insiden = soft reference (tanpa FK); pruning
  riwayat yang terkait alert dikerjakan di B4.4.
- Ground truth dan API key tidak pernah masuk ke sini (hanya teks pesan pengguna dan jawaban).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db.models import ChatMessage
from app.db.session import get_session_factory
from app.llm.prompts import ChatTurn

MAX_TURNS = 10  # satu giliran = pesan user + jawaban asisten
MAX_ROWS_PER_THREAD = 200
PAGE_DEFAULT, PAGE_MAX = 50, 100
BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
SessionFactory = Callable[[], Session]
Clock = Callable[[], datetime]


@dataclass
class TurnMeta:
    intent: str | None = None
    lang: str = "en"
    provider: str | None = None
    model: str | None = None
    cached: bool = False
    fallback: bool = False
    reason: str | None = None
    truncated: bool = False
    out_of_scope_ip: bool = False


def thread_filter(user_id: str, ref_id: str | None) -> tuple[object, ...]:
    return (ChatMessage.user_id == user_id, ChatMessage.ref_id == (ref_id or ""))


class ChatStore:
    def __init__(
        self,
        session_factory: SessionFactory | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._sf = session_factory
        self._clock = clock

    def _session(self) -> Session:
        return (self._sf or get_session_factory())()

    def _now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(UTC)

    def get(
        self, user_id: str, alert_id: str | None, max_turns: int | None = None
    ) -> list[ChatTurn]:
        """Konteks LLM: `max_turns` giliran terakhir dari jawaban LLM sungguhan, terlama dulu."""
        limit = 2 * (MAX_TURNS if max_turns is None else max(max_turns, 0))
        if limit == 0:
            return []
        stmt = (
            select(ChatMessage.author, ChatMessage.content)
            .where(
                *thread_filter(user_id, alert_id),
                ChatMessage.fallback.is_(False),
                ChatMessage.cached.is_(False),
                ChatMessage.superseded.is_(False),
            )
            .order_by(ChatMessage.id.desc())
            .limit(limit)
        )
        with self._session() as s:
            rows = list(s.execute(stmt))
        rows.reverse()
        return [ChatTurn("user" if a == "user" else "model", c) for a, c in rows]

    def add_turn(
        self,
        user_id: str,
        alert_id: str | None,
        user_text: str,
        assistant_text: str,
        meta: TurnMeta | None = None,
        *,
        regenerate: bool = False,
    ) -> None:
        """Simpan sepasang pesan. `regenerate` menandai pasangan lama (pertanyaan + intent sama) superseded."""
        m = meta or TurnMeta()
        ref, now = alert_id or "", self._now()
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            if regenerate:
                self._supersede_previous(s, user_id, ref, user_text, m.intent)
            for author, content in (("user", user_text), ("assistant", assistant_text)):
                bot = author == "assistant"
                s.add(
                    ChatMessage(
                        user_id=user_id,
                        ref_id=ref,
                        author=author,
                        content=content,
                        intent=m.intent,
                        lang=m.lang,
                        provider=m.provider if bot else None,
                        model=m.model if bot else None,
                        cached=m.cached,
                        fallback=m.fallback,
                        reason=m.reason,
                        truncated=m.truncated and bot,
                        out_of_scope_ip=m.out_of_scope_ip and bot,
                        created_at=now,
                    )
                )
            s.flush()
            self._cap(s, user_id, ref)
            s.commit()

    @staticmethod
    def _supersede_previous(
        s: Session, user_id: str, ref: str, text: str, intent: str | None
    ) -> None:
        base = (
            ChatMessage.user_id == user_id,
            ChatMessage.ref_id == ref,
            ChatMessage.superseded.is_(False),
        )
        uid = s.scalar(
            select(ChatMessage.id)
            .where(
                *base,
                ChatMessage.author == "user",
                ChatMessage.content == text,
                ChatMessage.intent == intent,
            )
            .order_by(ChatMessage.id.desc())
            .limit(1)
        )
        if uid is None:
            return
        reply = s.scalar(
            select(ChatMessage.id)
            .where(*base, ChatMessage.author == "assistant", ChatMessage.id > uid)
            .order_by(ChatMessage.id)
            .limit(1)
        )
        s.execute(
            update(ChatMessage)
            .where(ChatMessage.id.in_([i for i in (uid, reply) if i is not None]))
            .values(superseded=True)
        )

    @staticmethod
    def _cap(s: Session, user_id: str, ref: str) -> None:
        cutoff = s.scalar(
            select(ChatMessage.id)
            .where(ChatMessage.user_id == user_id, ChatMessage.ref_id == ref)
            .order_by(ChatMessage.id.desc())
            .offset(MAX_ROWS_PER_THREAD)
            .limit(1)
        )
        if cutoff is not None:
            s.execute(
                delete(ChatMessage).where(
                    ChatMessage.user_id == user_id,
                    ChatMessage.ref_id == ref,
                    ChatMessage.id <= cutoff,
                )
            )

    def page(
        self,
        user_id: str,
        alert_id: str | None,
        limit: int = PAGE_DEFAULT,
        before: int | None = None,
        include_superseded: bool = False,
    ) -> tuple[list[ChatMessage], bool]:
        """Halaman pesan milik `user_id`, urut naik. `before` = id pesan; mengambil yang lebih lama.

        Default hanya versi terbaru (superseded disembunyikan)."""
        limit = min(max(limit, 1), PAGE_MAX)
        stmt = select(ChatMessage).where(*thread_filter(user_id, alert_id))
        if not include_superseded:
            stmt = stmt.where(ChatMessage.superseded.is_(False))
        if before is not None:
            stmt = stmt.where(ChatMessage.id < before)
        stmt = stmt.order_by(ChatMessage.id.desc()).limit(limit + 1)
        with self._session() as s:
            rows = list(s.scalars(stmt))
        more = len(rows) > limit
        rows = rows[:limit]
        rows.reverse()
        return rows, more

    def clear(self) -> None:
        """Hanya untuk test."""
        with self._session() as s:
            s.execute(delete(ChatMessage))
            s.commit()


histories = ChatStore()
