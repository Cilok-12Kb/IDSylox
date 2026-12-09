"""Kompatibilitas: label PDF kini dari kamus i18n tunggal `app.i18n` (en | id)."""

from __future__ import annotations

from typing import Any

from app.i18n import LANGS, STRINGS, flag_text, norm_lang

__all__ = ["LANGS", "L", "flag_message"]


def L(lang: str) -> dict[str, str]:
    return STRINGS[norm_lang(lang)]


def flag_message(code: str, lang: str, **kw: Any) -> str:
    return flag_text(lang, code, **kw)
