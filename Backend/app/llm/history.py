"""Riwayat percakapan in-memory per (user, alert). Maks 10 giliran terakhir. DB di fase B4."""

from __future__ import annotations

import threading
from collections import deque

from app.llm.prompts import ChatTurn

MAX_TURNS = 10  # satu giliran = pesan user + jawaban asisten


class HistoryStore:
    def __init__(self, max_turns: int = MAX_TURNS) -> None:
        self._max = max_turns
        self._data: dict[tuple[str, str], deque[ChatTurn]] = {}
        self._lock = threading.Lock()

    def get(
        self, user_id: str, alert_id: str | None, max_turns: int | None = None
    ) -> list[ChatTurn]:
        """`max_turns` memangkas ke N giliran terakhir (1 giliran = pesan user + jawaban)."""
        with self._lock:
            items = list(self._data.get((user_id, alert_id or ""), ()))
        return (
            items[-2 * max_turns :]
            if max_turns is not None and max_turns >= 0
            else items
        )

    def add_turn(
        self, user_id: str, alert_id: str | None, user_text: str, assistant_text: str
    ) -> None:
        with self._lock:
            q = self._data.setdefault(
                (user_id, alert_id or ""), deque(maxlen=self._max * 2)
            )
            q.append(ChatTurn("user", user_text))
            q.append(ChatTurn("model", assistant_text))

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


histories = HistoryStore()
