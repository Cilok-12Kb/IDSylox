"""Penghitung persisten (tabel counters). Pemanggil yang melakukan commit."""

from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.models import Counter


def get_counter(session: Session, name: str, default: int = 0) -> int:
    value = session.scalar(select(Counter.value).where(Counter.name == name))
    return default if value is None else int(value)


def next_value(session: Session, name: str) -> int:
    """Naikkan 1 secara atomik dan kembalikan nilai baru (mulai dari 1)."""
    session.execute(insert(Counter).values(name=name, value=0).on_conflict_do_nothing())
    return int(
        session.execute(
            update(Counter)
            .where(Counter.name == name)
            .values(value=Counter.value + 1)
            .returning(Counter.value)
        ).scalar_one()
    )


def set_max(session: Session, name: str, value: int) -> int:
    """Set ke max(nilai sekarang, value); penghitung tidak pernah turun. Kembalikan nilai akhir."""
    stmt = insert(Counter).values(name=name, value=value)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Counter.name],
            set_={"value": func.max(Counter.value, stmt.excluded.value)},
        )
    )
    return get_counter(session, name)


def add(session: Session, name: str, amount: int) -> None:
    """Tambah `amount` (>= 0) ke penghitung kumulatif (mis. writer_dropped)."""
    if amount <= 0:
        return
    session.execute(insert(Counter).values(name=name, value=0).on_conflict_do_nothing())
    session.execute(
        update(Counter).where(Counter.name == name).values(value=Counter.value + amount)
    )


def set_value(session: Session, name: str, value: int) -> None:
    """Set nilai persis (boleh turun). Hanya untuk posisi/fingerprint replay; ID tidak boleh memakai ini."""
    stmt = insert(Counter).values(name=name, value=value)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Counter.name], set_={"value": stmt.excluded.value}
        )
    )
