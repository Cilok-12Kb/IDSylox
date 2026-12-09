"""Font Inter (teks) dan JetBrains Mono (IP, port, nama fitur) + aset logo. Lisensi OFL ada di assets/fonts/."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FONT_DIR = ASSETS / "fonts"
LOGO = ASSETS / "brand" / "idsylox-mark.svg"

SANS, SANS_B, SANS_I = "Inter", "Inter-Bold", "Inter-Italic"
MONO, MONO_B = "JetBrainsMono", "JetBrainsMono-Bold"
_FILES = {
    SANS: "Inter-Regular.ttf",
    SANS_B: "Inter-Bold.ttf",
    SANS_I: "Inter-Italic.ttf",
    MONO: "JetBrainsMono-Regular.ttf",
    MONO_B: "JetBrainsMono-Bold.ttf",
}


def register_fonts() -> None:
    """Idempoten. Tidak memakai font bawaan (Helvetica tidak punya →, ≤, ✓)."""
    if SANS in pdfmetrics.getRegisteredFontNames():
        return
    for name, file in _FILES.items():
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
    addMapping(SANS, 0, 0, SANS)
    addMapping(SANS, 1, 0, SANS_B)
    addMapping(SANS, 0, 1, SANS_I)
    addMapping(SANS, 1, 1, SANS_B)
    addMapping(MONO, 0, 0, MONO)
    addMapping(MONO, 1, 0, MONO_B)
    addMapping(MONO, 0, 1, MONO)
    addMapping(MONO, 1, 1, MONO_B)


@lru_cache
def sans_codepoints() -> frozenset[int]:
    """Codepoint yang ada di Inter; karakter lain (emoji, CJK) diganti '?' agar tidak muncul kotak kosong."""
    register_fonts()
    return frozenset(pdfmetrics.getFont(SANS).face.charToGlyph)
