"""State in-memory asisten: error terakhir (untuk status) dan cache jawaban (15 menit)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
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


@dataclass
class CachedAnswer:
    text: str
    model: str
    out_of_scope_ip: bool
    stored_at: float


class AnswerCache:
    """Kunci: (alertId, intent, provider, model). `free`, fallback, dan truncated TIDAK pernah disimpan."""

    def __init__(self, ttl: float = CACHE_TTL_SEC) -> None:
        self._ttl = ttl
        self._data: dict[tuple[str, str, str, str], CachedAnswer] = {}
        self._lock = threading.Lock()

    def get(self, key: tuple[str, str, str, str]) -> CachedAnswer | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            if time.monotonic() - item.stored_at > self._ttl:
                del self._data[key]
                return None
            return item

    def put(
        self,
        key: tuple[str, str, str, str],
        text: str,
        model: str,
        out_of_scope_ip: bool,
    ) -> None:
        if key[1] not in CACHEABLE_INTENTS:
            return
        with self._lock:
            self._data[key] = CachedAnswer(
                text, model, out_of_scope_ip, time.monotonic()
            )

    def drop(self, alert_id: str) -> None:
        with self._lock:
            for k in [k for k in self._data if k[0] == alert_id]:
                del self._data[k]

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


last_error = LastError()
answers = AnswerCache()
