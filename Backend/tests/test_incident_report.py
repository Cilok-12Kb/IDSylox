"""Laporan insiden terstruktur: skema, retry validasi, timeline dari server, guard IP, blocked, idempoten."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.conftest import ORIGIN

ALERT = "alert-0001"


def good(**over: Any) -> str:
    data: dict[str, Any] = {
        "title": "Exploits attempt against Ubuntu lab server",
        "summary": "Model flagged flow as Exploits with moderate confidence.",
        "affectedHosts": ["192.168.56.102"],
        "evidence": [
            {"description": "Predicted Exploits", "source": "prediction"},
            {"description": "Recall 0.65 for class", "source": "model_metrics"},
        ],
        "recommendedActions": [
            {
                "order": 1,
                "action": "[lab environment] sudo ufw status",
                "labEnvironment": True,
                "rationale": "Check firewall state",
            }
        ],
        "modelLimitations": "Precision 0.87, recall 0.65; often confused with Fuzzers.",
    }
    data.update(over)
    return json.dumps(data)


def create(c: TestClient, **body: Any) -> Any:
    return c.post(
        "/api/incidents",
        json={"alertId": ALERT, "generate": True, **body},
        headers=ORIGIN,
    )


def test_valid_report_saved_with_server_fields(
    analyst: TestClient, ai_on: None
) -> None:
    app.state.llm_provider = FakeLLMProvider(reports=[good()])
    r = create(analyst)
    assert r.status_code == 201
    inc = r.json()
    rep, meta = inc["reportData"], inc["reportMeta"]
    assert meta == {
        "aiGenerated": True,
        "model": "fake-model",
        "provider": "fake",
        "fallback": False,
        "reason": None,
    }
    alert = next(
        a
        for a in analyst.get("/api/alerts?pageSize=100").json()["items"]
        if a["id"] == ALERT
    )
    assert rep["severity"] == alert["severity"]  # severity = severity alert
    assert (
        rep["analystNotes"] == ""
        and rep["recommendedActions"][0]["labEnvironment"] is True
    )
    assert (
        len(rep["timeline"]) >= 3 and rep["timeline"][0]["time"] == alert["timestamp"]
    )
    assert "AI-generated" in inc["report"] and "[lab environment]" in inc["report"]


def test_llm_schema_has_no_timeline_severity_or_notes() -> None:
    from app.llm.schemas import LLMReport

    props = set(LLMReport.model_json_schema()["properties"])
    assert not props & {"timeline", "severity", "analystNotes"}
    ev = LLMReport.model_json_schema()["$defs"]["EvidenceItem"]["properties"]["source"][
        "enum"
    ]
    assert ev == [
        "prediction",
        "flow",
        "heuristic",
        "model_metrics",
        "pipeline_warning",
    ]


def test_llm_cannot_inject_timeline_severity_or_notes(
    analyst: TestClient, ai_on: None
) -> None:
    bad = good(
        timeline=[{"time": "x", "event": "fake"}], severity="low", analystNotes="pwned"
    )
    fake = FakeLLMProvider(reports=[bad, bad])
    app.state.llm_provider = fake
    r = create(
        analyst
    )  # extra=forbid -> tidak valid -> retry sekali -> tetap tidak valid
    assert r.status_code == 201 and len(fake.calls) == 2
    assert r.json()["reportMeta"] == {
        "aiGenerated": False,
        "model": None,
        "fallback": True,
        "reason": "invalid_output",
    }
    assert r.json()["reportData"] is None and "pwned" not in r.json()["report"]


def test_invalid_then_valid_retries_once_with_error_message(
    analyst: TestClient, ai_on: None
) -> None:
    fake = FakeLLMProvider(reports=["not json at all", good()])
    app.state.llm_provider = fake
    r = create(analyst)
    assert r.json()["reportMeta"]["aiGenerated"] is True and len(fake.calls) == 2
    retry_turns = fake.calls[1][1]
    assert (
        "failed validation" in retry_turns[-1].text and retry_turns[-2].role == "model"
    )


def test_out_of_scope_ips_are_redacted(analyst: TestClient, ai_on: None) -> None:
    body = good(
        summary="Traffic from 8.8.8.8 to 192.168.56.102; also 192.168.56.77 seen.",
        affectedHosts=["192.168.56.102", "10.0.0.5"],
        recommendedActions=[
            {
                "order": 1,
                "action": "block 1.2.3.4",
                "labEnvironment": False,
                "rationale": "see 192.168.56.101",
            }
        ],
    )
    app.state.llm_provider = FakeLLMProvider(reports=[body])
    rep = create(analyst).json()["reportData"]
    assert "8.8.8.8" not in rep["summary"] and "192.168.56.77" not in rep["summary"]
    assert (
        rep["summary"].count("[redacted]") == 2 and "192.168.56.102" in rep["summary"]
    )
    assert rep["affectedHosts"] == ["192.168.56.102"]
    assert "1.2.3.4" not in rep["recommendedActions"][0]["action"]
    assert (
        "192.168.56.101" in rep["recommendedActions"][0]["rationale"]
    )  # host lab sah tetap


@pytest.mark.parametrize(
    "reason", ["blocked", "timeout", "upstream_error", "auth_error"]
)
def test_llm_failure_gives_template_with_reason(
    analyst: TestClient, ai_on: None, reason: str
) -> None:
    app.state.llm_provider = FakeLLMProvider(report_error=reason)
    inc = create(analyst).json()
    assert (
        inc["reportMeta"]["fallback"] is True and inc["reportMeta"]["reason"] == reason
    )
    assert inc["reportData"] is None and inc["report"]  # template mock lama


def test_disabled_gives_template_and_is_idempotent(analyst: TestClient) -> None:
    r = create(analyst)
    assert r.status_code == 201 and r.json()["reportMeta"]["reason"] == "disabled"
    again = create(analyst)
    assert again.status_code == 200 and again.json()["id"] == r.json()["id"]


def test_generate_rate_limit_429(
    analyst: TestClient, ai_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()
    app.state.llm_provider = FakeLLMProvider(
        report_error="timeout"
    )  # gagal tetap dihitung
    statuses = [
        analyst.post(
            "/api/incidents",
            json={"alertId": f"alert-000{i}", "generate": True},
            headers=ORIGIN,
        )
        for i in (1, 2, 3)
    ]
    assert [r.status_code for r in statuses] == [201, 201, 429]
    assert int(statuses[2].headers["retry-after"]) >= 1
    # alert yang ditolak 429 tidak membuat insiden
    inc = analyst.get("/api/incidents").json()
    assert not any(
        i.get("source") == "ai_report" and "alert-0003" in i["alertIds"] for i in inc
    )


def test_plain_create_without_generate_unchanged(analyst: TestClient) -> None:
    r = analyst.post(
        "/api/incidents",
        json={"alertId": "alert-0002", "report": "# mine"},
        headers=ORIGIN,
    )
    assert r.status_code == 201 and r.json()["report"] == "# mine"
    assert r.json()["reportMeta"]["aiGenerated"] is False
    assert (
        analyst.post(
            "/api/incidents", json={"alertId": "zzz"}, headers=ORIGIN
        ).status_code
        == 404
    )
