"""PDF laporan: valid, bagian wajib, i18n penuh (id), format angka konsisten, evaluasi hanya replay."""

from __future__ import annotations

import io
import re

import pypdf
import pytest

from app.i18n import FLAGS, STRINGS, integer, num
from app.reports.pdf import render_incident_pdf
from tests.pdf_helpers import meta, report, snap, text_of


def test_pdf_is_valid_and_has_required_sections() -> None:
    pdf = render_incident_pdf(report(), snap(), meta())
    r = pypdf.PdfReader(io.BytesIO(pdf))
    assert pdf[:5] == b"%PDF-" and len(r.pages) >= 1
    t = text_of(pdf)
    for need in (
        "IDSylox Incident Report",
        "INC-0002",
        "v3",
        "AI-generated — review before use",
        "Model reliability",
        "Model limitations",
        "Batas model.",
        "Analyst notes",
        "Evaluation (replay only)",
        "Page 1 of",
        "Lab environment — not for production use",
        "sha256:",
        "ollama",
        "qwen3.5:4b",
        "UTC",
        "WIB",
    ):
        assert need in t, need
    assert re.search(r"sha256:[0-9a-f]{16}", t)
    assert (
        "Prediction" in t and "Model metrics" in t and "model_metrics" not in t
    )  # label manusiawi


def test_template_badge_and_numbers_use_one_format() -> None:
    t = text_of(render_incident_pdf(report(), snap(), meta(ai=False)))
    assert "Template (AI unavailable)" in t and "AI-generated" not in t
    flat = re.sub(
        r"[\u00a0\u202f ]+", " ", t
    )  # U+202F/U+00A0 boleh diekstrak sebagai spasi biasa
    assert (
        "135 622" in flat and "1 056" in flat and "2 758" in flat
    )  # ribuan: spasi, bukan koma
    assert "135,622" not in t and "1,056" not in t and "2,758" not in t
    assert "0.43" in t and "0.70" in t and "0,70" not in t
    assert (
        "src→dst" in t and "dst→src" in t and "↓" not in t and "↑" not in t
    )  # tanpa panah ambigu


def test_indonesian_pdf_has_no_english_dictionary_strings() -> None:
    t = text_of(render_incident_pdf(report(), snap(), meta("id")))
    for need in (
        "Laporan Insiden IDSylox",
        "Keandalan model",
        "Keterbatasan model",
        "Presisi",
        "Kelas",
        "sumber→tujuan",
        "tujuan→sumber",
        "byte",
        "paket",
        "Zona penting",
        "blok",
        "Zona reguler",
        "nilai",
        "Bukti",
        "Prediksi",
        "Metrik model",
        "Halaman 1 dari",
        "Evaluasi (khusus replay)",
        "RENDAH",
        "baru",
    ):
        assert need in t, need
    en, idn = STRINGS["en"], STRINGS["id"]
    english_only = {
        v for k, v in en.items() if v != idn[k] and len(v) >= 8 and "{" not in v
    }
    leaked = sorted(s for s in english_only if s in t)
    assert not leaked, leaked  # tidak ada string kamus Inggris yang bocor ke PDF id


def test_en_and_id_dictionaries_have_identical_keys() -> None:
    assert set(STRINGS["en"]) == set(STRINGS["id"]) and set(FLAGS["en"]) == set(
        FLAGS["id"]
    )
    assert all(
        STRINGS["en"][k].count("{") == STRINGS["id"][k].count("{")
        for k in STRINGS["en"]
    )


def test_number_rules() -> None:
    assert num(0.43, "id") == num(0.43, "en") == "0.43"
    assert (
        integer(135622, "id") == integer(135622, "en") == "135\u202f622"
    )  # U+202F, bukan koma
    assert (
        integer(999, "en") == "999"
        and integer(1000, "id") == "1\u202f000"
        and integer(0) == "0"
    )
    assert "," not in integer(12345678)


def test_evaluation_section_only_for_replay() -> None:
    assert "Evaluation (replay only)" in text_of(
        render_incident_pdf(report(), snap("replay"), meta())
    )
    sensor = text_of(render_incident_pdf(report(), snap("sensor", truth=None), meta()))
    assert "Evaluation" not in sensor and "Ground truth" not in sensor
    assert "Ground truth" not in text_of(
        render_incident_pdf(report(), snap("replay", truth=None), meta())
    )


def test_ip_mono_zone_text_and_missing_image() -> None:
    t = text_of(render_incident_pdf(report(), snap(), meta()))
    assert (
        "192.168.56.117:64282" in t
        and "0–24 px" in t
        and "144" in t
        and "592" in t
        and "128" in t
    )
    assert "Image unavailable" in text_of(
        render_incident_pdf(report(), snap(image=False), meta())
    )


@pytest.mark.parametrize("lang", ["en", "id"])
def test_render_is_deterministic(lang: str) -> None:
    assert render_incident_pdf(report(), snap(), meta(lang)) == render_incident_pdf(
        report(), snap(), meta(lang)
    )
