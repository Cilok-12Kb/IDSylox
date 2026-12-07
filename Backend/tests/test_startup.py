"""Startup: task replay dibatalkan rapi saat shutdown; artefak rusak -> app tidak start dengan pesan jelas."""
from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.ml import artifacts as art
from app.ml import runtime as rt


def test_replay_task_cancelled_cleanly_on_shutdown(monkeypatch: pytest.MonkeyPatch,
                                                   caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "0.1")
    get_settings.cache_clear()
    app = create_app()
    try:
        with caplog.at_level(logging.INFO), TestClient(app):
            task = app.state.feeder_task
            assert task is not None and not task.done()
        assert task.done() and task.cancelled()
        assert "Traceback" not in caplog.text and "level=ERROR" not in caplog.text
    finally:
        get_settings.cache_clear()


def test_startup_fails_with_clear_message_when_artifacts_invalid(monkeypatch: pytest.MonkeyPatch,
                                                                 tmp_path: Path) -> None:
    fresh = rt.Runtime()
    monkeypatch.setattr("app.main.runtime", fresh)
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))  # folder kosong: manifest.json hilang
    monkeypatch.setenv("LIVE_SOURCE", "mock")
    get_settings.cache_clear()
    try:
        with pytest.raises(art.ArtifactError, match="manifest.json hilang"), TestClient(create_app()):
            pass
        assert fresh.status == "error" and "manifest.json" in (fresh.error or "")
    finally:
        get_settings.cache_clear()
