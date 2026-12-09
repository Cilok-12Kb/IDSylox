"""Gaya & palet PDF (tema terang, ramah cetak). Aksen gradien cyan->violet hanya di garis header."""

from __future__ import annotations

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable

from app.reports.fonts import MONO, SANS, SANS_B, SANS_I

PAGE_W, PAGE_H = 210 * mm, 297 * mm
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 16 * mm, 18 * mm, 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X

INK = colors.HexColor("#0F172A")
MUTED = colors.HexColor("#475569")
LINE = colors.HexColor("#CBD5E1")
PANEL = colors.HexColor("#F1F5F9")
CYAN = colors.HexColor("#22D3EE")
VIOLET = colors.HexColor("#A78BFA")
ACCENT = colors.HexColor("#0891B2")
WARN_BG = colors.HexColor("#FEF3C7")
WARN_FG = colors.HexColor("#92400E")
OK_FG = colors.HexColor("#166534")

SEVERITY_COLORS = {  # teks gelap di atas latar terang agar terbaca saat dicetak hitam-putih
    "critical": colors.HexColor("#B91C1C"),
    "high": colors.HexColor("#C2410C"),
    "medium": colors.HexColor("#A16207"),
    "low": colors.HexColor("#0369A1"),
}


def _style(name: str, **kw: object) -> ParagraphStyle:
    base: dict[str, object] = {
        "fontName": SANS,
        "fontSize": 9,
        "leading": 12.5,
        "textColor": INK,
        "alignment": TA_LEFT,
    }
    base.update(kw)
    return ParagraphStyle(name, **base)  # type: ignore[arg-type]


STYLES = {
    "body": _style("body"),
    "small": _style("small", fontSize=7.5, leading=10, textColor=MUTED),
    "h1": _style("h1", fontName=SANS_B, fontSize=17, leading=21),
    "h2": _style(
        "h2",
        fontName=SANS_B,
        fontSize=11,
        leading=14,
        spaceBefore=10,
        spaceAfter=4,
        textColor=INK,
        keepWithNext=1,
    ),
    "label": _style("label", fontSize=7.5, leading=10, textColor=MUTED),
    "mono": _style("mono", fontName=MONO, fontSize=8, leading=11),
    "italic": _style(
        "italic", fontName=SANS_I, textColor=MUTED, fontSize=8, leading=11
    ),
    "li": _style("li", leftIndent=12, bulletIndent=2, spaceAfter=2),
    "cell": _style("cell", fontSize=8.5, leading=11.5),
    "cellb": _style("cellb", fontName=SANS_B, fontSize=8.5, leading=11.5),
}


class GradientRule(Flowable):
    """Garis header gradien cyan -> violet (satu-satunya tempat gradien dipakai)."""

    def __init__(self, width: float = CONTENT_W, height: float = 2.2) -> None:
        super().__init__()
        self.width, self.height = width, height

    def draw(self) -> None:
        steps = 48
        w = self.width / steps
        for i in range(steps):
            t = i / (steps - 1)
            c = colors.Color(
                CYAN.red + (VIOLET.red - CYAN.red) * t,
                CYAN.green + (VIOLET.green - CYAN.green) * t,
                CYAN.blue + (VIOLET.blue - CYAN.blue) * t,
            )
            self.canv.setFillColor(c)
            self.canv.setStrokeColor(c)
            self.canv.setLineWidth(0.2)
            self.canv.rect(i * w, 0, w + 0.3, self.height, stroke=0, fill=1)
