"""Satu kamus i18n server (en | id) untuk SEMUA teks buatan server: PDF, timeline, template laporan.

Teks hasil LLM tidak lewat sini; bahasanya dipaksa lewat instruksi `lang_instruction` di prompt laporan.
"""

from __future__ import annotations

from typing import Any

from app.i18n import en_pdf, en_text, id_pdf, id_text

LANGS = ("en", "id")
STRINGS: dict[str, dict[str, str]] = {
    "en": {**en_pdf.PDF, **en_text.TEXT},
    "id": {**id_pdf.PDF, **id_text.TEXT},
}
FLAGS: dict[str, dict[str, str]] = {"en": en_pdf.FLAGS, "id": id_pdf.FLAGS}


def norm_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "en"


def t(lang: str, key: str, **kw: Any) -> str:
    """Ambil string; KeyError bila kunci tidak ada (kunci en & id dijaga sama oleh test)."""
    return (
        STRINGS[norm_lang(lang)][key].format(**kw)
        if kw
        else STRINGS[norm_lang(lang)][key]
    )


def flag_text(lang: str, code: str, **kw: Any) -> str:
    return FLAGS[norm_lang(lang)][code].format(**kw)


def num(value: float, lang: str = "en", digits: int = 2) -> str:
    """Satu aturan angka untuk KEDUA bahasa: desimal titik (0.43). `lang` dipertahankan untuk kompatibilitas."""
    _ = lang
    return f"{value:.{digits}f}"


def integer(value: float, lang: str = "en") -> str:
    """Satu aturan ribuan untuk KEDUA bahasa: koma (135,622)."""
    _ = lang
    return f"{int(value):,}"
