"""Header PDF: logo SVG asli + judul + ID insiden/versi + waktu (UTC & WIB) + provider/model + badge."""

from __future__ import annotations

from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle
from svglib.svglib import svg2rlg

from app.reports.fonts import LOGO, SANS_B
from app.reports.labels import L
from app.reports.model import ReportMeta
from app.reports.styles import (
    CONTENT_W,
    LINE,
    MUTED,
    PANEL,
    STYLES,
    WARN_BG,
    WARN_FG,
    GradientRule,
)
from app.reports.text import mono, plain

S = STYLES


class Logo(Flowable):
    """Logo SVG asli (file tidak diubah) lewat svglib, diskalakan ke `size` pt."""

    def __init__(self, size: float = 34) -> None:
        super().__init__()
        self.size = size
        self.width = self.height = size
        self.drawing = svg2rlg(str(LOGO))

    def draw(self) -> None:
        d = self.drawing
        if d is None:
            return
        k = self.size / max(d.width, d.height)
        self.canv.saveState()
        self.canv.scale(k, k)
        renderPDF.draw(d, self.canv, 0, 0)
        self.canv.restoreState()


def _when(meta: ReportMeta, lang: str) -> str:
    lab = L(lang)
    return (
        f"{meta.created_utc:%Y-%m-%d %H:%M:%S} {lab['utc']}  ·  "
        f"{meta.created_wib:%Y-%m-%d %H:%M:%S} {lab['wib']}"
    )


def _chip_style(color: colors.Color) -> ParagraphStyle:
    return ParagraphStyle(
        "chip", parent=S["small"], textColor=color, fontSize=8.5, leading=11
    )


def header(meta: ReportMeta, lang: str) -> list[Flowable]:
    lab = L(lang)
    ai = meta.ai_generated and not meta.fallback_reason
    badge = lab["badge_ai"] if ai else lab["badge_template"]
    bg, fg = (WARN_BG, WARN_FG) if ai else (PANEL, MUTED)
    who = " · ".join(x for x in (meta.provider, meta.model) if x) or "—"
    title = Table(
        [
            [
                Logo(34),
                [
                    Paragraph(plain(lab["title"], 60), S["h1"]),
                    Paragraph(
                        f"{plain(lab['incident'])} {mono(meta.incident_id)}  ·  {plain(lab['version'])} <b>v{meta.version}</b>",
                        S["body"],
                    ),
                ],
            ]
        ],
        colWidths=[40, CONTENT_W - 40],
    )
    title.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    chip = Table(
        [
            [
                Paragraph(
                    f'<font name="{SANS_B}">{plain(badge, 60)}</font>', _chip_style(fg)
                )
            ]
        ],
        colWidths=[CONTENT_W],
    )
    chip.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    info = Paragraph(
        f"{plain(lab['created'])}: {plain(_when(meta, lang), 120)}<br/>"
        f"{plain(lab['provider'])}: {mono(who, 80)}",
        S["small"],
    )
    return [title, Spacer(1, 4), GradientRule(), Spacer(1, 5), info, Spacer(1, 5), chip]
