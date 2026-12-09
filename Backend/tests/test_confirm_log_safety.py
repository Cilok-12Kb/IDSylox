"""Header X-Confirm-Password (dan password) tidak boleh muncul di log mana pun atau di respons error."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import RedactSecretsFilter
from app.main import app
from app.reports.store import ReportStore
from tests.conftest import ANALYST, ORIGIN

LEAK = "Leak-Canary-Password-9f3a"


def _all_log_text(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> str:
    out = capsys.readouterr()
    return "\n".join([*(r.getMessage() for r in caplog.records), out.out, out.err])


def _hit_everything(c: TestClient) -> None:
    hdr = {**ORIGIN, "X-Confirm-Password": LEAK}
    c.put("/api/settings", json={"theme": "dark"}, headers=hdr)  # salah (403)
    c.put("/api/settings", json={"bogus": 1}, headers=hdr)  # validasi body (422)
    c.delete("/api/reports/rpt-aaaaaaaaaaaa", headers=hdr)  # salah (403)
    c.delete(
        "/api/reports/rpt-aaaaaaaaaaaa",
        headers={**ORIGIN, "X-Confirm-Password": LEAK * 40},
    )  # terlalu panjang
    c.delete("/api/reports/rpt-aaaaaaaaaaaa", headers=hdr)  # rate limited (429)
    c.get("/api/settings", headers={"X-Confirm-Password": LEAK})


def test_no_log_or_error_body_contains_the_confirm_password(
    analyst: TestClient,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    _hit_everything(analyst)
    long = analyst.delete(
        "/api/reports/rpt-aaaaaaaaaaaa",
        headers={**ORIGIN, "X-Confirm-Password": LEAK * 40},
    )
    assert LEAK not in long.text
    text = _all_log_text(caplog, capsys)
    assert LEAK not in text and "x-confirm-password" not in text.lower()


def test_error_handler_path_does_not_log_the_header(
    analyst: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rid = analyst.post(
        "/api/incidents/INC-0001/reports", json={"language": "en"}, headers=ORIGIN
    ).json()["reportId"]

    def boom(self: ReportStore, report_id: str) -> bool:
        raise RuntimeError("boom")

    monkeypatch.setattr(ReportStore, "delete", boom)
    caplog.set_level(logging.DEBUG)
    with TestClient(app, raise_server_exceptions=False) as c:
        c.post(
            "/api/auth/login",
            json={"email": ANALYST[0], "password": ANALYST[1], "remember": False},
            headers=ORIGIN,
        )
        r = c.delete(
            f"/api/reports/{rid}", headers={**ORIGIN, "X-Confirm-Password": ANALYST[1]}
        )
    assert r.status_code == 500 and ANALYST[1] not in r.text
    text = _all_log_text(caplog, capsys)
    assert ANALYST[1] not in text and "x-confirm-password" not in text.lower()


def test_redact_filter_masks_header_values_as_last_resort() -> None:
    rec = logging.LogRecord(
        "x",
        logging.INFO,
        "f",
        1,
        "headers=%s",
        ({"X-Confirm-Password": LEAK, "a": "b"},),
        None,
    )
    assert RedactSecretsFilter().filter(rec) is True
    assert LEAK not in rec.getMessage() and "[REDACTED]" in rec.getMessage()
    raw = logging.LogRecord(
        "x", logging.INFO, "f", 1, "x-confirm-password: " + LEAK, None, None
    )
    RedactSecretsFilter().filter(raw)
    assert LEAK not in raw.getMessage()


def test_server_config_does_not_enable_header_logging() -> None:
    """uvicorn access log hanya memuat metode/path/status; tidak ada kode proyek yang mencetak request.headers."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    offenders = [
        str(p)
        for p in root.rglob("*.py")
        if "request.headers" in p.read_text(encoding="utf-8")
        and "logger" in p.read_text(encoding="utf-8")
        and "headers"
        in "".join(
            ln
            for ln in p.read_text(encoding="utf-8").splitlines()
            if "logger." in ln or "log." in ln
        )
    ]
    assert offenders == []
