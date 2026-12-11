"""Pemeriksa format angka pada teks jawaban LLM (hanya untuk test dan log; teks TIDAK pernah diubah otomatis).

Aturan proyek: desimal selalu TITIK di EN dan ID (0.93); ribuan = spasi tipis U+202F (135 622) pada angka sisipan backend.
`find_decimal_comma` menandai pola desimal-koma (0,93 / 93,5%) di luar code span/blok kode, dan TIDAK menandai
ribuan berformat koma dari LLM (grup tepat 3 digit seperti 135,622; itu bukan desimal) maupun daftar angka biasa "1, 2, 3".
"""

from __future__ import annotations

import re

_FENCE = re.compile(r"```.*?```", re.DOTALL)
_SPAN = re.compile(r"`[^`\n]*`")
# angka, koma, 1-2 digit desimal; tidak diawali digit/koma/titik, tidak diikuti digit; dan koma TANPA spasi sesudahnya
_DECIMAL_COMMA = re.compile(r"(?<![\d,.])\d{1,3},\d{1,2}(?!\d)")
_DOT_DECIMAL = re.compile(r"(?<![\d.])\d+\.\d+(?![\d.])")


def _prose(text: str) -> str:
    return _SPAN.sub(" ", _FENCE.sub(" ", text))


def find_decimal_comma(text: str) -> list[str]:
    """Daftar potongan yang tampak seperti desimal-koma (di luar kode)."""
    return [m.group(0) for m in _DECIMAL_COMMA.finditer(_prose(text))]


def has_mixed_decimals(text: str) -> bool:
    """True bila satu jawaban memakai desimal titik DAN desimal koma sekaligus."""
    prose = _prose(text)
    return bool(_DECIMAL_COMMA.search(prose)) and bool(_DOT_DECIMAL.search(prose))
