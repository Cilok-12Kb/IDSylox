"""Mode replay end-to-end: lifespan, health, flow/alert dari pipeline asli, detail alert, WebSocket."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from tests.conftest import ADMIN, ORIGIN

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


@pytest.fixture
def replay_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "0.2")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            r = c.post(
                "/api/auth/login",
                json={"email": ADMIN[0], "password": ADMIN[1], "remember": False},
                headers=ORIGIN,
            )
            assert r.status_code == 200
            yield c
    finally:
        get_settings.cache_clear()


def test_health_reports_replay_distribution(replay_client: TestClient) -> None:
    h = replay_client.get("/api/health").json()
    info = h["liveSourceInfo"]
    assert h["model"] == "ready" and h["liveSource"] == "replay"
    assert info["label"] == "Replay (NF-UNSW-NB15-v3 test)" and info["rows"] > 0
    assert sum(info["classDistribution"].values()) == info["rows"]
    assert set(info["classDistribution"]) <= set(CLASS_NAMES)


def test_flows_and_alerts_come_from_real_pipeline(replay_client: TestClient) -> None:
    flows = replay_client.get("/api/flows?pageSize=100").json()["items"]
    assert flows and all(f["source"] == "replay" for f in flows)
    assert all(
        f["srcIp"].startswith("192.168.56.") and f["dstIp"].startswith("192.168.56.")
        for f in flows
    )
    assert all(f["groundTruth"] == f["label"] for f in flows)
    alerts = replay_client.get("/api/alerts?pageSize=100").json()["items"]
    assert alerts and all(
        a["attackClass"] != "Benign" and a["status"] == "new" for a in alerts
    )
    assert {a["severity"] for a in alerts} <= {"critical", "high", "medium", "low"}


def test_alert_detail_has_real_probabilities_features_ground_truth(
    replay_client: TestClient,
) -> None:
    alert = replay_client.get("/api/alerts?pageSize=1").json()["items"][0]
    d = replay_client.get(f"/api/alerts/{alert['id']}").json()
    assert (
        d["classNames"] == CLASS_NAMES
        and list(d["prediction"]["probabilities"]) == CLASS_NAMES
    )
    probs = d["prediction"]["probabilities"]
    assert abs(sum(probs.values()) - 1) < 1e-5
    assert (
        d["prediction"]["predictedClass"]
        == max(probs, key=probs.get)
        == alert["attackClass"]
    )
    assert len(d["featureVector"]) == 736 and all(
        0.0 <= v <= 1.0 for v in d["featureVector"]
    )
    assert len(d["featureOrderHash"]) == 64
    assert (
        d["groundTruth"] in CLASS_NAMES
        and d["source"] == "replay"
        and isinstance(d["warnings"], list)
    )
    ex = d["explanation"]
    assert ex["label"] == "heuristic" and len(ex["topContributions"]) <= 8
    scores = [c["score"] for c in ex["topContributions"]]
    assert scores == sorted(scores, reverse=True)
    assert replay_client.get("/api/alerts/alert-9999").status_code == 404


def test_model_may_disagree_with_ground_truth(replay_client: TestClient) -> None:
    """Label asli hanya disimpan sebagai groundTruth; tidak dipakai sebagai prediksi."""
    flows = replay_client.get("/api/flows?pageSize=100").json()["items"]
    assert all("groundTruth" in f and "predictedClass" in f for f in flows)
    assert (
        sum(f["predictedClass"] == f["groundTruth"] for f in flows) < len(flows)
        or len(flows) < 60
    )


def test_feed_keeps_running_and_websocket_streams(replay_client: TestClient) -> None:
    before = replay_client.get("/api/flows?pageSize=1").json()["total"]
    with replay_client.websocket_connect("/api/ws/live", headers=ORIGIN) as ws:
        msg: dict[str, Any] = ws.receive_json()
    assert set(msg) == {"flow", "alert", "data"} and msg["flow"]["source"] == "replay"
    assert replay_client.get("/api/flows?pageSize=1").json()["total"] > before


def test_dashboard_traffic_and_latency_kpi(replay_client: TestClient) -> None:
    d = replay_client.get("/api/dashboard").json()
    assert (
        len(d["traffic"]) == 1440
        and sum(c["count"] for c in d["classDistribution"]) > 0
    )
    lat = next(k for k in d["kpis"] if k["key"] == "latency")
    assert lat["unit"] == "ms" and lat["value"] > 0
