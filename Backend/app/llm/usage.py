"""Anggaran harian dan cooldown kuota Gemini, disimpan di DB (tabel llm_usage dan llm_cooldown).

Tidak reset saat restart maupun saat client dibuat ulang (llm_fingerprint berubah). Kunci state: (provider, model);
API key TIDAK PERNAH disimpan atau dicatat.

- Hari = tanggal di zona America/Los_Angeles (reset kuota harian Gemini), bukan hari lokal/UTC.
- Cooldown = waktu UTC wall-clock (`until`), bukan time.monotonic(). Maksimal 24 jam: nilai lebih jauh dianggap
  rusak, di-clamp, dan dicatat warning. Nilai yang tidak bisa dibaca dibuang (warning).
- `acquire()` atomik dalam satu transaksi BEGIN IMMEDIATE: cek cooldown, lalu satu UPDATE bersyarat
  (requests < budget) dan cek rowcount. Dua request bersamaan tidak bisa melewati budget.
- Dipanggil sebelum SETIAP request yang benar-benar dikirim ke Gemini (termasuk retry setelah 5xx). Penolakan lokal
  (cooldown, budget habis) melempar LLMError tanpa menambah hitungan.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import String, cast, delete, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import LlmCooldown, LlmUsage
from app.db.session import get_session_factory
from app.llm.base import LLMError
from app.llm.state import last_error

logger = logging.getLogger("idsylox.llm.usage")
QUOTA_TZ = ZoneInfo(
    "America/Los_Angeles"
)  # butuh paket tzdata di Windows (dipin di requirements)
MAX_COOLDOWN_SEC = 24 * 3600.0
BUDGET_RETRY_SEC = 3600.0  # petunjuk "coba lagi" saat budget habis (nilai lama)
BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
SessionFactory = Callable[[], Session]
Clock = Callable[[], datetime]


def quota_day(now: datetime) -> str:
    """Tanggal (YYYY-MM-DD) di America/Los_Angeles untuk waktu `now`."""
    aware = now if now.tzinfo else now.replace(tzinfo=UTC)
    return aware.astimezone(QUOTA_TZ).date().isoformat()


def _parse_utc(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class GeminiUsage:
    def __init__(
        self, session_factory: SessionFactory | None = None, clock: Clock | None = None
    ) -> None:
        self._sf = session_factory
        self._clock = clock

    def _session(self) -> Session:
        return (self._sf or get_session_factory())()

    def _now(self) -> datetime:
        raw = self._clock() if self._clock else datetime.now(UTC)
        return raw.replace(tzinfo=UTC) if raw.tzinfo is None else raw.astimezone(UTC)

    def _cooldown_remaining(
        self, s: Session, provider: str, model: str, now: datetime
    ) -> float | None:
        """Sisa detik cooldown aktif, atau None. Membersihkan/meng-clamp nilai rusak (pemanggil commit)."""
        where = (LlmCooldown.provider == provider, LlmCooldown.model == model)
        # Dibaca sebagai teks mentah agar nilai rusak tidak membuat pembacaan ORM gagal.
        raw = s.execute(
            select(cast(LlmCooldown.until, String)).where(*where)
        ).scalar_one_or_none()
        if raw is None:
            return None
        try:
            until = _parse_utc(str(raw))
        except (ValueError, TypeError):
            logger.warning(
                "cooldown_until rusak untuk %s/%s: dibuang (tidak bisa dibaca)",
                provider,
                model,
            )
            s.execute(delete(LlmCooldown).where(*where))
            return None
        remaining = (until - now).total_seconds()
        if remaining > MAX_COOLDOWN_SEC:
            logger.warning(
                "cooldown_until untuk %s/%s terlalu jauh (%.0f dtk > %.0f dtk): di-clamp",
                provider,
                model,
                remaining,
                MAX_COOLDOWN_SEC,
            )
            clamped = now + timedelta(seconds=MAX_COOLDOWN_SEC)
            s.execute(
                update(LlmCooldown).where(*where).values(until=clamped, updated_at=now)
            )
            remaining = MAX_COOLDOWN_SEC
        return remaining if remaining > 0 else None  # tepat di `until` = sudah berakhir

    def acquire(self, provider: str, model: str, budget: int) -> None:
        """Konsumsi 1 request secara atomik, atau LLMError('quota') tanpa menambah hitungan."""
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            now = self._now()
            remaining = self._cooldown_remaining(s, provider, model, now)
            if remaining is not None:
                s.commit()  # simpan pembersihan/clamp
                raise LLMError("quota", retry_after=remaining)
            day = quota_day(now)
            key = (
                LlmUsage.provider == provider,
                LlmUsage.model == model,
                LlmUsage.day == day,
            )
            s.execute(
                insert(LlmUsage)
                .values(
                    provider=provider, model=model, day=day, requests=0, updated_at=now
                )
                .on_conflict_do_nothing()
            )
            res = s.execute(
                update(LlmUsage)
                .where(*key, LlmUsage.requests < budget)
                .values(requests=LlmUsage.requests + 1, updated_at=now)
            )
            s.commit()
            if res.rowcount != 1:
                raise LLMError(
                    "quota", retry_after=BUDGET_RETRY_SEC, detail="daily_budget"
                )

    def set_cooldown(self, provider: str, model: str, seconds: float) -> float:
        """Mulai cooldown `seconds` dari sekarang (UTC), maksimal 24 jam. Mengembalikan detik efektif."""
        if seconds > MAX_COOLDOWN_SEC:
            logger.warning(
                "retry delay %.0f dtk melebihi batas, cooldown dibatasi %.0f dtk",
                seconds,
                MAX_COOLDOWN_SEC,
            )
        wait = min(max(seconds, 0.0), MAX_COOLDOWN_SEC)
        now = self._now()
        stmt = insert(LlmCooldown).values(
            provider=provider,
            model=model,
            until=now + timedelta(seconds=wait),
            reason="quota",
            updated_at=now,
        )
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            s.execute(
                stmt.on_conflict_do_update(
                    index_elements=[LlmCooldown.provider, LlmCooldown.model],
                    set_={
                        "until": stmt.excluded.until,
                        "reason": stmt.excluded.reason,
                        "updated_at": stmt.excluded.updated_at,
                    },
                )
            )
            s.commit()
        return wait

    def cooldown_remaining(self, provider: str, model: str) -> float | None:
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            remaining = self._cooldown_remaining(s, provider, model, self._now())
            s.commit()
            return remaining

    def used_today(self, provider: str, model: str) -> int:
        with self._session() as s:
            value = s.scalar(
                select(LlmUsage.requests).where(
                    LlmUsage.provider == provider,
                    LlmUsage.model == model,
                    LlmUsage.day == quota_day(self._now()),
                )
            )
            return int(value or 0)


def restore_last_error(cfg: Settings, usage: GeminiUsage | None = None) -> None:
    """Startup: cooldown yang masih aktif -> isi lastError (quota) agar /assistant/status konsisten."""
    if cfg.llm_provider != "gemini" or not cfg.gemini_configured:
        return
    remaining = (usage or GeminiUsage()).cooldown_remaining("gemini", cfg.gemini_model)
    if remaining:
        last_error.set("quota", remaining)

        return remaining if remaining > 0 else None  # tepat di `until` = sudah berakhir
