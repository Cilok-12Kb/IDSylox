"""Test API: Origin/CSRF, pagination, detail alert, asisten, halaman Model (artefak asli)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import ANALYST, ORIGIN

CLASS_NAMES = [
    "Benign",
    "Analysis",
    "Backdoor",
    "DoS",
    "Exploits",
    "Fuzzers",
    "Generic",
    "Reconnaissance",
    "Shellcode",
    "Worms",
]


def test_origin_required_for_unsafe_methods(analyst: TestClient) -> None:
    body = {"status": "resolved"}
    assert analyst.patch("/api/alerts/alert-0001", json=body).status_code == 403
    assert (
        analyst.patch(
            "/api/alerts/alert-0001",
            json=body,
            headers={"Origin": "http://evil.example"},
        ).status_code
        == 403
    )
    assert (
        analyst.patch("/api/alerts/alert-0001", json=body, headers=ORIGIN).status_code
        == 200
    )


def test_dev_allows_own_origin_for_swagger(analyst: TestClient) -> None:
    own = {"Origin": f"http://localhost:{get_settings().port}"}
    assert (
        analyst.patch(
            "/api/alerts/alert-0001", json={"status": "new"}, headers=own
        ).status_code
        == 200
    )


def test_settings_update_needs_password_confirmation(analyst: TestClient) -> None:
    body = {"confidenceThreshold": 0.8}
    assert analyst.put("/api/settings", json=body, headers=ORIGIN).status_code == 403
    bad = analyst.put(
        "/api/settings",
        json=body,
        headers={**ORIGIN, "X-Confirm-Password": "wrong-password"},
    )
    assert bad.status_code == 403 and bad.json() == {
        "detail": "Password confirmation failed"
    }
    assert analyst.get("/api/settings").status_code == 200
    ok = analyst.put(
        "/api/settings", json=body, headers={**ORIGIN, "X-Confirm-Password": ANALYST[1]}
    )
    assert ok.status_code == 200 and ok.json()["confidenceThreshold"] == 0.8
    analyst.put(
        "/api/settings",
        json={"confidenceThreshold": 0.7},
        headers={**ORIGIN, "X-Confirm-Password": ANALYST[1]},
    )


def test_settings_confirmation_rate_limited_and_audited(
    analyst: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="idsylox.audit")
    hdr = {**ORIGIN, "X-Confirm-Password": "wrong-password"}
    codes = [
        analyst.put("/api/settings", json={"theme": "dark"}, headers=hdr).status_code
        for _ in range(6)
    ]
    assert codes == [403] * 5 + [429]
    msgs = [r.getMessage() for r in caplog.records if r.name == "idsylox.audit"]
    assert len(msgs) == 6 and all("action=settings.update" in m for m in msgs)
    assert not any("wrong-password" in m or ANALYST[1] in m for m in msgs)


def test_me_has_no_role(analyst: TestClient) -> None:
    assert set(analyst.get("/api/auth/me").json()) == {"id", "name", "email"}


def test_pagination_limits(analyst: TestClient) -> None:
    assert analyst.get("/api/alerts?pageSize=101").status_code == 422
    assert analyst.get("/api/flows?pageSize=101").status_code == 422
    r = analyst.get("/api/alerts?pageSize=5&page=2")
    body = r.json()
    assert (
        r.status_code == 200
        and body["pageSize"] == 5
        and body["page"] == 2
        and len(body["items"]) == 5
    )


def test_alert_detail_shape_and_class_names(analyst: TestClient) -> None:
    d = analyst.get("/api/alerts/alert-0001").json()
    assert d["classNames"] == CLASS_NAMES
    assert list(d["prediction"]["probabilities"]) == CLASS_NAMES
    assert abs(sum(d["prediction"]["probabilities"].values()) - 1) < 1e-6
    assert len(d["featureValues"]) == 736
    assert analyst.get("/api/alerts/nope").status_code == 404


def test_assistant_template_fallback_is_sse(analyst: TestClient) -> None:
    """GEMINI_ENABLED default false: jawaban = template mock lewat SSE dengan flag fallback."""
    r = analyst.post(
        "/api/assistant/chat",
        json={"alertId": "alert-0001", "message": "buat laporan"},
        headers=ORIGIN,
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith(
        "text/event-stream"
    )
    assert (
        "event: delta" in r.text
        and '"fallback": true' in r.text
        and '"reason": "disabled"' in r.text
    )
    bad = analyst.post(
        "/api/assistant/chat", json={"alertId": "zzz", "message": "hi"}, headers=ORIGIN
    )
    assert bad.status_code == 404


def test_model_page_uses_real_artifacts(analyst: TestClient) -> None:
    m = analyst.get("/api/model").json()
    root = get_settings().artifact_path
    mc = json.loads((root / "model_config.json").read_text(encoding="utf-8"))
    ic = json.loads((root / "image_config.json").read_text(encoding="utf-8"))
    assert m["classNames"] == mc["class_names"] == CLASS_NAMES
    assert m["architecture"]["totalParams"] == mc["architecture"]["n_params"]
    assert (
        sum(layer["params"] for layer in m["architecture"]["layers"])
        == mc["architecture"]["n_params"]
    )
    assert m["overall"]["accuracy"] == mc["test_metrics"]["accuracy"]
    assert [x["attackClass"] for x in m["metrics"]] == CLASS_NAMES
    assert all("accuracy" not in x and "prAuc" in x for x in m["metrics"])
    assert sum(map(sum, m["confusion"])) == mc["test_metrics"]["n_test"]
    assert (
        m["dataset"]["test"] == mc["test_metrics"]["n_test"]
        and m["dataset"]["samples"] == 2139427
    )
    assert (
        m["latency"]["device"] == "backend-cpu"
        and m["latency"]["valueMs"] > 0
        and len(m["version"]) == 8
    )
    rep = m["extra"]["representation"]
    assert (
        rep["imgRows"],
        rep["nImportantFeatures"],
        rep["nRegularFeatures"],
        rep["nPaddingPixels"],
    ) == (
        ic["img_rows"],
        ic["n_important_features"],
        ic["n_regular_features"],
        ic["n_padding_pixels"],
    )
    assert rep["mappingHash"] == ic["config_hash"]
