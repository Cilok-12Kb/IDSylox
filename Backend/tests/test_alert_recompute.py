"""B4.4a: detail alert di luar memori dihitung ulang dari raw_json (identik dengan pipeline); model_sha256 berbeda."""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.llm.context import build_alert_context
from app.main import create_app
from app.ml.runtime import runtime
from app.reports.reliability import build_reliability
from tests.test_alert_persistence_api import login


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("ALERT_RETENTION_DAYS", "0")
    monkeypatch.setenv("ALERT_MAX_ROWS", "0")
    get_settings.cache_clear()
    with get_engine().begin() as c:
        for t in ("alerts", "flows"):
            c.execute(text(f"DELETE FROM {t}"))
        c.execute(text("DELETE FROM counters WHERE name IN ('alert_seq','flow_seq')"))
    try:
        yield
    finally:
        get_settings.cache_clear()


def test_detail_outside_memory_recomputes_features_identically(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        store = c.app.state.store  # type: ignore[attr-defined]
        aid = store.alerts[0]["id"]
        flow_id = store.alerts[0]["flowId"]
        live = c.get(f"/api/alerts/{aid}").json()
        want = store.extras[flow_id].features.copy()
        c.portal.call(c.app.state.alert_writer.flush_now)  # type: ignore[union-attr]  # baris pasti di DB
        store.extras.pop(flow_id)  # paksa jalur DB: fitur dihitung ulang dari raw_json
        store.flows[:] = [f for f in store.flows if f["id"] != flow_id]
        store.alerts[:] = [a for a in store.alerts if a["id"] != aid]
        again = c.get(f"/api/alerts/{aid}").json()
    assert again["featureVector"] == live["featureVector"]  # diff 0
    assert np.array_equal(np.array(again["featureVector"], dtype=np.float32), want)
    assert again["prediction"]["probabilities"] == live["prediction"]["probabilities"]
    assert again["groundTruth"] == live["groundTruth"]
    assert again["modelMismatch"] is False and again["alert"]["id"] == aid


def test_different_model_sha256_still_shows_detail_with_a_warning(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        store = c.app.state.store  # type: ignore[attr-defined]
        aid = store.alerts[0]["id"]
        flow_id = store.alerts[0]["flowId"]
        c.portal.call(c.app.state.alert_writer.flush_now)  # type: ignore[union-attr]
        with get_engine().begin() as conn:
            conn.execute(text("UPDATE flows SET model_sha256='old-model'"))
        store.extras.pop(flow_id)  # detail dibaca dari DB (model lama)
        d = c.get(f"/api/alerts/{aid}").json()
        assert (
            d["modelMismatch"] is True
        )  # tetap tampil, plus peringatan (field aditif)
        assert d["featureVector"] and d["prediction"]["probabilities"]
        store.extras.pop(flow_id, None)
        ctx = build_alert_context(store, aid, runtime.pipeline)
        assert ctx is not None and ctx["modelMismatch"] is True
        assert "model_mismatch" in [f["code"] for f in build_reliability(ctx)["flags"]]
