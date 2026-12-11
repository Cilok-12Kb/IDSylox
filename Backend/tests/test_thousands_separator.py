"""B4.6: ribuan = spasi tipis tanpa pemutus baris (U+202F); desimal titik; font PDF; aturan di prompt; LLM tidak diubah."""

from __future__ import annotations

import io
import re

import pypdf
import pytest
from reportlab.pdfbase import pdfmetrics

from app.i18n import THOUSANDS_SEP, integer, num
from app.llm import prompts
from app.llm.fallback import explain
from app.llm.numfmt import find_decimal_comma
from app.reports.fonts import MONO, MONO_B, SANS, SANS_B, SANS_I, register_fonts
from app.reports.pdf import render_incident_pdf
from app.reports.text import clean, mono, plain
from tests.pdf_helpers import meta, report, snap, text_of
from tests.test_decimal_format import CTX

NNBSP, NBSP = "\u202f", "\u00a0"


@pytest.mark.parametrize("lang", ["en", "id"])
def test_integer_uses_the_narrow_no_break_space_in_both_languages(lang: str) -> None:
    assert THOUSANDS_SEP == NNBSP
    assert integer(135622, lang) == f"135{NNBSP}622"
    assert (
        integer(1056, lang) == f"1{NNBSP}056"
        and integer(12345678, lang) == f"12{NNBSP}345{NNBSP}678"
    )
    assert integer(999, lang) == "999" and integer(0, lang) == "0"
    assert "," not in integer(12345678, lang) and "." not in integer(12345678, lang)
    assert num(0.43, lang) == "0.43"  # desimal tetap titik


def test_the_separator_never_breaks_a_line_and_is_not_a_regular_space() -> None:
    sep = integer(135622)[3]
    assert sep == NNBSP and sep != " " and not re.fullmatch(r"[ \t\r\n]", sep)
    assert len(integer(135622).split()) == 1 or NNBSP in integer(
        135622
    )  # str.split() memperlakukannya spasi


def test_inter_has_the_glyph_but_jetbrains_mono_does_not_so_mono_maps_it_to_nbsp() -> (
    None
):
    register_fonts()
    for name in (SANS, SANS_B, SANS_I):
        assert ord(NNBSP) in pdfmetrics.getFont(name).face.charToGlyph, name
    for name in (MONO, MONO_B):
        face = pdfmetrics.getFont(name).face.charToGlyph
        assert ord(NNBSP) not in face and ord(NBSP) in face, name  # alasan pemetaan
    assert NNBSP not in mono(integer(135622)) and NBSP in mono(integer(135622))
    assert NNBSP in plain(integer(135622)) and "?" not in clean(
        integer(135622)
    )  # Inter: dipertahankan


@pytest.mark.parametrize("lang", ["en", "id"])
def test_pdf_shows_thousands_with_a_space_and_never_a_comma(lang: str) -> None:
    pdf = render_incident_pdf(report(), snap(), meta(lang))
    t = text_of(pdf)
    flat = re.sub(r"[\u00a0\u202f ]+", " ", t)
    assert "135 622" in flat and "1 056" in flat and "2 758" in flat
    assert "135,622" not in t and "1,056" not in t and "2,758" not in t
    assert "0.43" in t and "0,43" not in t  # desimal titik
    assert (
        "?" not in re.findall(r"\d[\u00a0\u202f ]+\S*", t)[0:1]
    )  # tidak ada glyph pengganti di angka
    fonts = {
        str(f.get_object().get("/BaseFont"))
        for page in pypdf.PdfReader(io.BytesIO(pdf)).pages
        for f in (page["/Resources"].get("/Font") or {}).values()
    }
    assert any("JetBrainsMono" in f for f in fonts) and any("Inter" in f for f in fonts)


def test_the_reliability_table_support_number_in_inter_keeps_the_thin_space() -> None:
    t = text_of(render_incident_pdf(report(), snap(), meta("id")))
    flat = re.sub(r"[\u00a0\u202f ]+", " ", t)
    assert (
        "3 304" in flat and "3,304" not in t
    )  # kolom Support (Inter) memakai pemisah yang sama


@pytest.mark.parametrize("lang", ["en", "id"])
def test_fallback_template_numbers_use_the_separator_and_dot(lang: str) -> None:
    text = explain(
        {
            **CTX,
            "modelPerformanceForPredictedClass": {
                **CTX["modelPerformanceForPredictedClass"],
                "support": 90,
            },
        },
        lang,
    )
    assert (
        "90" in text
        and not find_decimal_comma(text)
        and "," not in re.sub(r"[^\d,]", "", text.replace(", ", " "))
    )


def test_prompts_tell_the_model_to_use_space_or_no_separator_never_comma() -> None:
    assert prompts.PROMPT_VERSION == "p4"
    for lang in ("en", "id"):
        rule = prompts.ANSWER_LANGUAGES[lang]
        assert (
            "thousands with a space or no separator" in rule and "never a comma" in rule
        )
        for intent in prompts.INTENTS:
            last = prompts.build_turns([], "q", {"a": 1}, intent, lang)[-1].text
            assert "thousands with a space or no separator" in last, (intent, lang)
    for sysprompt in (prompts.SYSTEM_PROMPT, prompts.SYSTEM_PROMPT_COMPACT):
        low = sysprompt.lower()
        assert (
            "thousands with a space or no separator" in low and "never a comma" in low
        )
    for lang in ("en", "id"):
        task = prompts.report_turns("m", {"a": 1}, lang)[0].text
        assert "135 622" in task and ("never a comma" in task or "jangan koma" in task)


def test_thousands_comma_from_the_llm_is_neither_flagged_nor_rewritten() -> None:
    answer = "ada 135,622 flow dan 1,056 byte; confidence 0.93"
    assert find_decimal_comma(answer) == []  # bukan desimal
    assert (
        find_decimal_comma(f"ada 135{NNBSP}622 flow") == []
        and find_decimal_comma("ada 135 622 flow") == []
    )
