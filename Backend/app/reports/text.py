"""Sanitasi teks untuk ReportLab Paragraph. SEMUA teks dari LLM/data alert lewat sini sebelum jadi markup.

Urutan: buang karakter kontrol -> batasi panjang -> ganti glyph yang tidak ada di font -> XML-escape ->
baru tambahkan markup AMAN milik kita (bold, code, IP mono). Tag apa pun dari input menjadi teks biasa.
"""

from __future__ import annotations

import re
from xml.sax.saxutils import escape

from app.reports.fonts import MONO, sans_codepoints

_CONTROL = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]"
)
_SPACES = re.compile(r"[ \t\r\n]+")
_CODE = re.compile(r"`([^`\n]{1,200})`")
_BOLD = re.compile(r"\*\*([^*\n]{1,200})\*\*")
_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]*\d)")
_ALLOWED_WS = {" ", "\n", "\t"}

DEFAULT_MAX = 600


def clean(value: object, max_len: int = DEFAULT_MAX) -> str:
    """Teks polos aman: tanpa karakter kontrol, panjang dibatasi, glyph tak dikenal -> '?'."""
    text = _CONTROL.sub("", "" if value is None else str(value))
    text = _SPACES.sub(" ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    known = sans_codepoints()
    return "".join(ch if ord(ch) in known or ch in _ALLOWED_WS else "?" for ch in text)


def plain(value: object, max_len: int = DEFAULT_MAX) -> str:
    """Teks polos yang sudah di-escape (untuk dipakai langsung di Paragraph)."""
    return escape(clean(value, max_len))


def mono(value: object, max_len: int = 200) -> str:
    """Nilai teknis (IP, port, nama fitur, angka) dalam font mono.

    JetBrains Mono tidak punya glyph U+202F (spasi tipis pemisah ribuan): dipetakan ke U+00A0 yang ada di font
    itu (lebar spasi biasa) dan juga tidak memutus baris."""
    text = plain(value, max_len).replace("\u202f", "\u00a0")
    return f'<font name="{MONO}">{text}</font>'


def _ips_to_mono(escaped: str) -> str:
    return _IPV4.sub(lambda m: f'<font name="{MONO}">{m.group(0)}</font>', escaped)


def _inline(segment: str) -> str:
    """Segmen non-kode (sudah di-escape): **tebal** dan IP mono."""
    out, last = [], 0
    for m in _BOLD.finditer(segment):
        out.append(_ips_to_mono(segment[last : m.start()]))
        out.append(f"<b>{_ips_to_mono(m.group(1))}</b>")
        last = m.end()
    out.append(_ips_to_mono(segment[last:]))
    return "".join(out)


def rich(value: object, max_len: int = DEFAULT_MAX) -> str:
    """Teks LLM -> markup aman: `kode` mono, **tebal**, IP mono. Tag dari input tetap berupa teks literal."""
    esc = escape(clean(value, max_len))
    out, last = [], 0
    for m in _CODE.finditer(esc):
        out.append(_inline(esc[last : m.start()]))
        out.append(f'<font name="{MONO}">{m.group(1)}</font>')
        last = m.end()
    out.append(_inline(esc[last:]))
    return "".join(out)
