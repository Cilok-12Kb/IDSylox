"""render_incident_pdf(report, alert, meta) -> bytes. A4 portrait, tema terang, footer + hash konten tiap halaman.

Keamanan: semua teks LLM/alert lewat `app.reports.text` (kontrol dibuang, panjang dibatasi, XML-escape).
Tidak ada URL/gambar eksternal. Render deterministik: metadata PDF (tanggal/ID) dipaku ke `meta.created_at`.
"""

from __future__ import annotations

import hashlib
import io
import json
from typing import Any

from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Spacer

from app.llm.schemas import IncidentReport
from app.reports import body
from app.reports.fonts import MONO, SANS, register_fonts
from app.reports.header import header
from app.reports.imagesection import image_section
from app.reports.labels import LANGS, L
from app.reports.model import AlertSnapshot, ReportMeta
from app.reports.sections import alert_section, reliability_section
from app.reports.styles import (
    CONTENT_W,
    LINE,
    MARGIN_BOTTOM,
    MARGIN_TOP,
    MARGIN_X,
    MUTED,
    PAGE_H,
    PAGE_W,
)
from app.reports.text import clean


def content_hash(report: IncidentReport, alert: AlertSnapshot, meta: ReportMeta) -> str:
    """SHA-256 KONTEN laporan (bukan byte PDF): stabil untuk data yang sama; 16 karakter pertama ada di footer."""
    payload: dict[str, Any] = {
        "report": report.model_dump(),
        "incident": meta.incident_id,
        "version": meta.version,
        "created": meta.created_at.isoformat(),
        "alert": alert.alert_id,
        "pred": alert.predicted_class,
        "conf": round(alert.confidence, 6),
        "sev": alert.severity,
        "flow": alert.flow,
        "src": alert.data_source,
        "rel": alert.reliability,
        "lang": meta.language,
        "img": hashlib.sha256(alert.image.tobytes()).hexdigest()
        if alert.image is not None
        else None,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()


class _Numbered(Canvas):
    """Canvas dua-lintasan agar footer bisa menulis 'Page X of Y'."""

    def __init__(
        self,
        *args: Any,
        footer: tuple[str, str, str, str] = ("", "", "", ""),
        **kw: Any,
    ) -> None:
        super().__init__(*args, **kw)
        self._footer, self._saved = footer, []

    def showPage(self) -> None:
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int) -> None:
        text, page, of, digest = self._footer
        y = MARGIN_BOTTOM - 8 * mm
        self.setStrokeColor(LINE)
        self.setLineWidth(0.5)
        self.line(MARGIN_X, y + 4 * mm, PAGE_W - MARGIN_X, y + 4 * mm)
        self.setFillColor(MUTED)
        self.setFont(SANS, 7)
        self.drawString(
            MARGIN_X, y, f"{text}  ·  {page} {self._pageNumber} {of} {total}"
        )
        self.setFont(MONO, 7)
        self.drawRightString(PAGE_W - MARGIN_X, y, f"sha256:{digest[:16]}")


def render_incident_pdf(
    report: IncidentReport, alert: AlertSnapshot, meta: ReportMeta
) -> bytes:
    register_fonts()
    lang = meta.language if meta.language in LANGS else "en"
    lab = L(lang)
    digest = content_hash(report, alert, meta)
    buf = io.BytesIO()
    doc = BaseDocTemplate(
        buf,
        pagesize=(PAGE_W, PAGE_H),
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=clean(f"{lab['title']} {meta.incident_id} v{meta.version}", 120),
        author="IDSylox",
        subject=clean(report.title, 160),
        creator="IDSylox",
        invariant=True,
    )
    frame = Frame(
        MARGIN_X,
        MARGIN_BOTTOM,
        CONTENT_W,
        PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
        id="main",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame])])
    story = [
        *header(meta, lang),
        *alert_section(alert, lang),
        *image_section(alert, lang),
        *reliability_section(alert, lang),
        *body.summary_block(report, lang),
        *body.evidence_block(report, lang),
        *body.actions_block(report, lang),
        *body.limitations_block(report, lang),
        *body.timeline_block(report, lang),
        *body.notes_block(report, lang),
        *body.evaluation_block(alert, lang),
        Spacer(1, 1),
    ]
    _ = PageBreak
    footer = (lab["footer"], lab["page"], lab["of"], digest)
    doc.build(story, canvasmaker=lambda *a, **k: _Numbered(*a, footer=footer, **k))
    return buf.getvalue()
