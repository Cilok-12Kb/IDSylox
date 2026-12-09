"""B3.2: status asisten, lastError, label insiden (chat tidak membuat insiden)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.llm.fake import FakeLLMProvider
from app.main import app
from tests.conftest import ORIGIN
from tests.test_assistant_api import post


def test_status_shape_never_has_secrets(analyst: TestClient, ai_on: None) -> None:
    st = analyst.get("/api/assistant/status").json()
    assert {
        "provider",
        "model",
        "available",
        "effectiveConfig",
        "lastError",
        "privacy",
        "local",
    } <= set(st)
    assert "Google Gemini" in st["privacy"] and st["local"] is False
    assert "test-fake-key" not in json.dumps(st)
    app.state.llm_provider = FakeLLMProvider(fail_before="timeout")
    post(analyst, {"alertId": "alert-0001", "message": "x", "intent": "explain"})
    err = analyst.get("/api/assistant/status").json()["lastError"]
    assert err["reason"] == "timeout" and err["at"]
    app.state.llm_provider = FakeLLMProvider()
    post(analyst, {"alertId": "alert-0002", "message": "x", "intent": "explain"})
    assert analyst.get("/api/assistant/status").json()["lastError"] is None


def test_none_provider_status_and_privacy(analyst: TestClient) -> None:
    st = analyst.get("/api/assistant/status").json()
    assert (st["provider"], st["enabled"], st["configured"], st["available"]) == (
        "none",
        False,
        False,
        None,
    )
    assert "Nothing is sent" in st["privacy"]


def test_chat_never_creates_incidents(analyst: TestClient, ai_on: None) -> None:
    before = analyst.get("/api/incidents").json()
    app.state.llm_provider = FakeLLMProvider()
    for intent in ("explain", "mitigate", "false_positive", "free"):
        post(analyst, {"alertId": "alert-0001", "message": "m", "intent": intent})
    after = analyst.get("/api/incidents").json()
    assert len(after) == len(before) and not any(
        i.get("source") == "ai_report" for i in after
    )
    created = analyst.post(
        "/api/incidents",
        json={"alertId": "alert-0001", "generate": True},
        headers=ORIGIN,
    )
    assert (
        created.status_code == 201
    )  # insiden hanya lewat endpoint ini (tombol Create Incident Report)


def test_template_incident_can_be_replaced_by_ai_report(
    analyst: TestClient, ai_on: None
) -> None:
    app.state.llm_provider = FakeLLMProvider(report_error="timeout")
    first = analyst.post(
        "/api/incidents",
        json={"alertId": "alert-0003", "generate": True},
        headers=ORIGIN,
    )
    assert first.json()["reportMeta"]["fallback"] is True
    app.state.llm_provider = FakeLLMProvider(
        reports=[
            json.dumps(
                {
                    "title": "t",
                    "summary": "s",
                    "affectedHosts": [],
                    "evidence": [{"description": "d", "source": "flow"}],
                    "recommendedActions": [
                        {
                            "order": 1,
                            "action": "a",
                            "labEnvironment": False,
                            "rationale": "r",
                        }
                    ],
                    "modelLimitations": "m",
                }
            )
        ]
    )
    second = analyst.post(
        "/api/incidents",
        json={"alertId": "alert-0003", "generate": True},
        headers=ORIGIN,
    )
    assert (
        second.json()["id"] == first.json()["id"]
        and second.json()["reportMeta"]["aiGenerated"] is True
    )
