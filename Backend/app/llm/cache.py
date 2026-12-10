"""Cache jawaban LLM di DB (tabel llm_answer_cache), dipakai bersama SEMUA akun (isi tidak bergantung pengguna).

- Kunci = sha256 dari [PROMPT_VERSION, intent, ref alert, lang, provider, model, (pertanyaan ternormalisasi
  hanya untuk intent free)]. Naikkan PROMPT_VERSION (llm/prompts.py) bila prompt berubah -> semua entri lama miss.
- TTL 15 menit lewat `expires_at` (UTC wall-clock, bukan monotonic). Entri kedaluwarsa diabaikan saat baca dan
  dihapus saat menulis (tanpa scheduler).
- Hanya jawaban LLM yang valid yang ditulis (pemanggil menjamin: bukan fallback/template, bukan error/blocked/
  invalid_output, bukan terpotong). Intent di luar CACHEABLE_INTENTS (mis. free) tidak pernah ditulis.
- Isinya hanya teks jawaban LLM. Ground truth tidak pernah masuk ke LLM, jadi tidak pernah masuk ke sini.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.models import LlmAnswerCache
from app.db.session import get_session_factory
from app.llm import prompts
from app.llm.state import CACHE_TTL_SEC, CACHEABLE_INTENTS

BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
SessionFactory = Callable[[], Session]
Clock = Callable[[], datetime]


def normalize_question(text: str) -> str:
    """Normalisasi untuk kunci intent free: NFKC, huruf kecil (casefold), spasi dirapatkan."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def make_cache_key(
    *,
    intent: str,
    ref_id: str | None,
    lang: str,
    provider: str,
    model: str,
    question: str | None = None,
) -> str:
    parts = [prompts.PROMPT_VERSION, intent, ref_id or "", lang, provider, model]
    if intent == "free":
        parts.append(normalize_question(question or ""))
    blob = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


@dataclass
class CachedAnswer:
    text: str
    model: str
    out_of_scope_ip: bool


class AnswerCache:
    def __init__(
        self,
        session_factory: SessionFactory | None = None,
        clock: Clock | None = None,
        ttl: float = CACHE_TTL_SEC,
    ) -> None:
        self._sf = session_factory
        self._clock = clock
        self._ttl = ttl

    def _session(self) -> Session:
        return (self._sf or get_session_factory())()

    def _now(self) -> datetime:
        raw = self._clock() if self._clock else datetime.now(UTC)
        return raw.replace(tzinfo=UTC) if raw.tzinfo is None else raw.astimezone(UTC)

    def get(self, key: str) -> CachedAnswer | None:
        """Entri yang belum kedaluwarsa (expires_at > sekarang), atau None."""
        with self._session() as s:
            row = s.scalar(
                select(LlmAnswerCache).where(
                    LlmAnswerCache.cache_key == key,
                    LlmAnswerCache.expires_at > self._now(),
                )
            )
            if row is None:
                return None
            return CachedAnswer(row.text, row.model, row.out_of_scope_ip)

    def put(
        self,
        key: str,
        *,
        ref_id: str,
        intent: str,
        provider: str,
        model: str,
        lang: str,
        text: str,
        out_of_scope_ip: bool,
    ) -> None:
        """Tulis/timpa entri (Regenerate menimpa). Sekaligus menghapus entri yang sudah kedaluwarsa."""
        if intent not in CACHEABLE_INTENTS or not text.strip():
            return
        now = self._now()
        values = {
            "cache_key": key,
            "ref_id": ref_id,
            "intent": intent,
            "provider": provider,
            "model": model,
            "lang": lang,
            "prompt_version": prompts.PROMPT_VERSION,
            "text": text,
            "out_of_scope_ip": out_of_scope_ip,
            "created_at": now,
            "expires_at": now + timedelta(seconds=self._ttl),
        }
        stmt = insert(LlmAnswerCache).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[LlmAnswerCache.cache_key],
            set_={k: stmt.excluded[k] for k in values if k != "cache_key"},
        )
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            s.execute(delete(LlmAnswerCache).where(LlmAnswerCache.expires_at <= now))
            s.execute(stmt)
            s.commit()

    def purge_expired(self) -> int:
        with self._session() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            res = s.execute(
                delete(LlmAnswerCache).where(LlmAnswerCache.expires_at <= self._now())
            )
            s.commit()
            return int(res.rowcount or 0)

    def count(self) -> int:
        with self._session() as s:
            return int(s.scalar(select(func.count()).select_from(LlmAnswerCache)) or 0)

    def clear(self) -> None:
        """Hanya untuk test."""
        with self._session() as s:
            s.execute(delete(LlmAnswerCache))
            s.commit()


answers = AnswerCache()
