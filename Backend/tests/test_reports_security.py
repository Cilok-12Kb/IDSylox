"""Keamanan PDF: teks LLM berbahaya di-escape, karakter kontrol dibuang, panjang dibatasi, glyph tak dikenal."""

from __future__ import annotations

import io

import pypdf

from app.llm.schemas import EvidenceItem, RecommendedAction
from app.reports.pdf import render_incident_pdf
from app.reports.text import clean, rich
from tests.pdf_helpers import meta, report, snap, text_of

EVIL = (
    '<font size=99>BIG</font> <img src="http://evil.example/x.png"/> <a href="http://x">l</a> '
    "<para><b>unclosed \x00\x07\x1b[31m ctrl & <<>> </unknown>"
)


def test_hostile_llm_text_is_escaped_and_does_not_break_render() -> None:
    pdf = render_incident_pdf(
        report(
            title=EVIL[:120],
            summary=EVIL,
            modelLimitations=EVIL,
            evidence=[EvidenceItem(source="flow", description=EVIL)],
            recommendedActions=[
                RecommendedAction(
                    order=1, action=EVIL, labEnvironment=False, rationale=EVIL
                )
            ],
        ),
        snap(),
        meta(),
    )
    t = text_of(pdf)
    assert (
        "<font size=99>" in t and 'src="http://evil.example/x.png"' in t
    )  # tampil sebagai TEKS literal
    assert "\x00" not in t and "\x07" not in t and "\x1b" not in t
    assert b"/URI" not in pdf  # tidak ada tautan aktif
    assert len(pypdf.PdfReader(io.BytesIO(pdf)).pages) >= 1


def test_text_helpers() -> None:
    assert "<" not in rich("<b>x</b>").replace("<b>", "").replace("</b>", "").replace(
        "&lt;", ""
    )  # tag input di-escape
    assert rich("`<i>`").count("&lt;i&gt;") == 1
    assert (
        clean("a\x00b\x1fc") == "abc"
        and clean("x" * 5000, 100).endswith("…")
        and len(clean("x" * 5000, 100)) == 100
    )
    assert "?" in clean("ok 🛡 日本語") and "🛡" not in clean("ok 🛡")


def test_overlong_fields_are_truncated() -> None:
    t = text_of(render_incident_pdf(report(summary="A" * 20000), snap(), meta()))
    assert "A" * 1600 not in t and "…" in t


def test_unsupported_glyphs_become_question_marks() -> None:
    t = text_of(render_incident_pdf(report(summary="ok 🛡 日本語 end"), snap(), meta()))
    assert "ok" in t and "end" in t and "🛡" not in t and "日" not in t
