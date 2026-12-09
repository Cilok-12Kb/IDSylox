"""Isi laporan lewat API: bahasa dipaksa, timeline template, judul keandalan, tanpa tindakan berbasis IP tampilan."""

from __future__ import annotations

import json
import re

from fastapi.testclient import TestClient

from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.conftest import ORIGIN
from tests.pdf_helpers import text_of

INC = "INC-0001"
IP_ACTION = re.compile(
    r"same (display |source )?ip|block.*(source|ip)|ufw\s+(deny|reject|limit)\s+from",
    re.IGNORECASE,
)


def make(c: TestClient, lang: str = "en") -> dict:
    r = c.post(f"/api/incidents/{INC}/reports", json={"language": lang}, headers=ORIGIN)
    assert r.status_code == 201, r.text
    return r.json()


def pdf_text(c: TestClient, meta: dict) -> str:
    return text_of(c.get(f"/api/reports/{meta['reportId']}/pdf").content)


def test_template_pdf_is_fully_indonesian_with_server_timeline(
    analyst: TestClient,
) -> None:
    t = pdf_text(analyst, make(analyst, "id"))
    assert "Laporan Insiden IDSylox" in t and "Template (AI tidak tersedia)" in t
    assert (
        "Laporan template dibuat (AI tidak tersedia: AI dimatikan); menunggu tinjauan analis"
        in t
    )
    assert (
        "local_unavailable" not in t and "disabled" not in t and "AI-assisted" not in t
    )
    assert (
        "Model memprediksi" in t
        and "Bandingkan dengan alert lain berkelas prediksi sama" in t
    )


def test_template_pdf_english_timeline_and_no_ip_based_action(
    analyst: TestClient,
) -> None:
    t = pdf_text(analyst, make(analyst))
    assert (
        "Template report generated (AI unavailable: AI is turned off); pending analyst review"
        in t
    )
    assert "Compare with other alerts of the same predicted class in this period" in t
    assert not IP_ACTION.search(t), IP_ACTION.search(
        t
    )  # replay: tidak ada tindakan berbasis IP tampilan


def test_template_title_follows_reliability(analyst: TestClient) -> None:
    t = pdf_text(analyst, make(analyst))
    assert (
        "flagged against the lab target" in t
        or "Possible" in t
        and "activity (low confidence)" in t
    )


def _ai_body(title: str) -> str:
    return json.dumps(
        {
            "title": title,
            "summary": "s",
            "affectedHosts": ["192.168.56.102"],
            "evidence": [{"description": "d", "source": "flow"}],
            "recommendedActions": [
                {
                    "order": 1,
                    "action": "Compare with other flows from the same display IP",
                    "labEnvironment": False,
                    "rationale": "r",
                },
                {
                    "order": 2,
                    "action": "`sudo ss -tulpn`",
                    "labEnvironment": True,
                    "rationale": "r",
                },
            ],
            "modelLimitations": "m",
        }
    )


def test_ai_report_forces_language_drops_ip_actions_and_ai_timeline(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(reports=[_ai_body("Exploits attack confirmed")])
    app.state.llm_provider = fake
    meta = make(analyst, "id")
    assert (
        meta["aiGenerated"] is True
        and meta["provider"] == "fake"
        and meta["fallbackReason"] is None
    )
    prompt = fake.calls[0][1][0].text
    assert "Bahasa Indonesia" in prompt and "forced" in prompt.lower()
    assert "NO action may be based on a source or display IP" in prompt
    t = pdf_text(analyst, meta)
    assert (
        "Dibuat AI — tinjau sebelum dipakai" in t
        and "Laporan dibuat dengan bantuan AI" in t
    )
    assert "same display IP" not in t and "AI-assisted" not in t
    assert "Template" not in t.split("Ringkasan alert")[0]


def test_english_prompt_instruction_and_low_confidence_title(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(reports=[_ai_body("Exploits attack confirmed")])
    app.state.llm_provider = fake
    meta = make(analyst, "en")
    assert "in English" in fake.calls[0][1][0].text
    t = pdf_text(analyst, meta)
    low = "activity (low confidence)" in t
    assert (
        "Exploits attack confirmed" in t
    ) != low  # judul dipaksa server bila keandalan rendah; bila tidak, apa adanya


def test_llm_failure_still_makes_template_pdf(analyst: TestClient, ai_on: None) -> None:
    app.state.llm_provider = FakeLLMProvider(report_error="timeout")
    meta = make(analyst)
    assert meta["aiGenerated"] is False and meta["fallbackReason"] == "timeout"
    t = pdf_text(analyst, meta)
    assert "Template (AI unavailable)" in t and "AI timed out" in t


def test_replay_display_ip_is_not_an_affected_host_and_decimals_use_a_dot(
    analyst: TestClient, ai_on: None
) -> None:
    body = json.loads(_ai_body("x"))
    body["affectedHosts"] = ["192.168.56.102", "192.168.56.110"]
    fake = FakeLLMProvider(reports=[json.dumps(body)])
    app.state.llm_provider = fake
    t = pdf_text(analyst, make(analyst, "id"))
    hosts = [ln for ln in t.splitlines() if ln.startswith("Host terdampak")]
    assert hosts and "192.168.56.110" not in hosts[0] and "192.168.56.102" in hosts[0]
    assert (
        "TITIK" in fake.calls[0][1][0].text
        and "dot" not in fake.calls[0][1][0].text.split("TITIK")[0][-5:]
    )


def test_report_incident_alert_ids_come_from_the_incident(analyst: TestClient) -> None:
    inc = analyst.get(f"/api/incidents/{INC}").json()["incident"]
    assert make(analyst)["alertId"] in inc["alertIds"]
