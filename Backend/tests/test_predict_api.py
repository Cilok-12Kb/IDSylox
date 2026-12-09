"""/api/predict, /api/model/feature-order, /api/health, latensi resmi, 503 saat model belum siap."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.ml.runtime import runtime
from tests.conftest import ORIGIN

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


@pytest.fixture(scope="module")
def flows() -> list[dict[str, object]]:
    raw = pd.read_csv(get_settings().artifact_path / "golden_test_raw.csv")
    return (
        raw.drop(columns=["test_row_index", "Attack_Label"]).head(8).to_dict("records")
    )


def test_predict_requires_login(
    anon: TestClient, flows: list[dict[str, object]]
) -> None:
    assert (
        anon.post("/api/predict", json={"flows": flows[:1]}, headers=ORIGIN).status_code
        == 401
    )
    assert anon.get("/api/model/feature-order").status_code == 401


def test_predict_returns_real_predictions(
    analyst: TestClient, flows: list[dict[str, object]]
) -> None:
    r = analyst.post("/api/predict", json={"flows": flows}, headers=ORIGIN)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["classNames"] == CLASS_NAMES and len(body["results"]) == len(flows)
    for res in body["results"]:
        assert (
            abs(sum(res["probabilities"]) - 1) < 1e-5
            and len(res["probabilities"]) == 10
        )
        assert (
            res["predictedClass"]
            == CLASS_NAMES[res["probabilities"].index(max(res["probabilities"]))]
        )
        assert res["confidence"] == pytest.approx(max(res["probabilities"]))
        assert res["severity"] in {"none", "critical", "high", "medium", "low"}
        assert (res["severity"] == "none") == (res["predictedClass"] == "Benign")


def test_predict_ignores_label_and_display_columns(
    analyst: TestClient, flows: list[dict[str, object]]
) -> None:
    plain = analyst.post(
        "/api/predict", json={"flows": flows[:2]}, headers=ORIGIN
    ).json()
    extra = [
        {
            **f,
            "Attack_Label": 9,
            "IPV4_SRC_ADDR": "192.168.56.101",
            "FLOW_START_MILLISECONDS": 1,
        }
        for f in flows[:2]
    ]
    assert (
        analyst.post("/api/predict", json={"flows": extra}, headers=ORIGIN).json()
        == plain
    )


def test_predict_null_only_for_imputed_columns(
    analyst: TestClient, flows: list[dict[str, object]]
) -> None:
    ok = analyst.post(
        "/api/predict",
        json={"flows": [{**flows[0], "SRC_TO_DST_SECOND_BYTES": None}]},
        headers=ORIGIN,
    )
    assert ok.status_code == 200
    bad = analyst.post(
        "/api/predict", json={"flows": [{**flows[0], "IN_BYTES": None}]}, headers=ORIGIN
    )
    assert bad.status_code == 422


def test_predict_rejects_missing_column_wrong_type_and_fraction(
    analyst: TestClient, flows: list[dict[str, object]]
) -> None:
    f = dict(flows[0])
    del f["MIN_TTL"]
    assert (
        analyst.post("/api/predict", json={"flows": [f]}, headers=ORIGIN).status_code
        == 422
    )
    assert (
        analyst.post(
            "/api/predict",
            json={"flows": [{**flows[0], "IN_BYTES": "x"}]},
            headers=ORIGIN,
        ).status_code
        == 422
    )
    r = analyst.post(
        "/api/predict", json={"flows": [{**flows[0], "IN_BYTES": 10.5}]}, headers=ORIGIN
    )
    assert r.status_code == 422
    assert "IN_BYTES" in r.text and "10.5" in r.text  # menyebut kolom & nilai


def test_predict_batch_limits(
    analyst: TestClient, flows: list[dict[str, object]]
) -> None:
    assert (
        analyst.post("/api/predict", json={"flows": []}, headers=ORIGIN).status_code
        == 422
    )
    too_many = analyst.post(
        "/api/predict", json={"flows": [flows[0]] * 1025}, headers=ORIGIN
    )
    assert too_many.status_code == 422
    assert (
        analyst.post(
            "/api/predict", json={"flows": [flows[0]] * 1024}, headers=ORIGIN
        ).status_code
        == 200
    )


def test_predict_body_over_2mb_is_413(analyst: TestClient) -> None:
    r = analyst.post(
        "/api/predict",
        content=b"x" * (2 * 1024 * 1024 + 1),
        headers={**ORIGIN, "Content-Type": "application/json"},
    )
    assert r.status_code == 413 and r.json() == {"detail": "Request body too large"}


def test_predict_503_when_model_not_ready(
    analyst: TestClient, flows: list[dict[str, object]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runtime, "status", "loading")
    r = analyst.post("/api/predict", json={"flows": flows[:1]}, headers=ORIGIN)
    assert r.status_code == 503 and r.json() == {"detail": "Model is loading"}


def test_feature_order_endpoint(analyst: TestClient) -> None:
    body = analyst.get("/api/model/feature-order").json()
    assert len(body["featureOrder"]) == 736 and len(body["hash"]) == 64
    import hashlib

    assert (
        body["hash"]
        == hashlib.sha256("\n".join(body["featureOrder"]).encode()).hexdigest()
    )


def test_health_reports_model_and_live_source(anon: TestClient) -> None:
    h = anon.get("/api/health").json()
    assert h["status"] == "ok" and h["model"] == "ready" and h["liveSource"] == "mock"
    assert h["liveSourceInfo"] is None


def test_official_latency_is_startup_cpu_benchmark(analyst: TestClient) -> None:
    lat = analyst.get("/api/model").json()["latency"]
    assert (
        lat["device"] == "backend-cpu" and lat["valueMs"] > 0 and lat["batch64Ms"] > 0
    )
    assert lat["valueMs"] == round(runtime.latency_ms[1], 2)
