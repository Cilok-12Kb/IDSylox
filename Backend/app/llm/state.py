"""State in-memory asisten: error terakhir (untuk status UI). Cache jawaban ada di DB (llm/cache.py)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from typing import Any

CACHE_TTL_SEC = 15 * 60
CACHEABLE_INTENTS = {"explain", "mitigate", "false_positive"}


class LastError:
    """Error LLM terakhir: {reason, at, retryAt}. Tanpa isi prompt/jawaban."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._value: dict[str, Any] | None = None

    def set(self, reason: str, retry_after: float | None = None) -> None:
        now = datetime.now(UTC)
        retry = (
            (now + timedelta(seconds=retry_after)).isoformat(timespec="seconds")
            if retry_after
            else None
        )
        with self._lock:
            self._value = {
                "reason": reason,
                "at": now.isoformat(timespec="seconds"),
                "retryAt": retry,
            }

    def clear(self) -> None:
        with self._lock:
            self._value = None

    def get(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._value) if self._value else None


last_error = LastError()
