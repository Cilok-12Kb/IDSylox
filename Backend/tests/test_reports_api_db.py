"""B4.1 lewat API: DELETE saat PDF hilang, impor index.json saat startup, JSON tidak berubah."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.main import create_app
from app.reports.store import PUBLIC_FIELDS, get_report_store
from tests.conftest import ANALYST, ORIGIN
from tests.reports_db_helpers import entry

INC = "INC-0001"
CONFIRM_OK = {"X-Confirm-Password": ANALYST[1]}


def make(c: TestClient, incident: str = INC) -> dict[str, object]:
    r = c.post(
        f"/api/incidents/{incident}/reports", json={"language": "en"}, headers=ORIGIN
    )
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


def test_response_shape_is_unchanged(analyst: TestClient) -> None:
    created = make(analyst)
    assert set(created) == set(PUBLIC_FIELDS)
    listed = analyst.get("/api/reports").json()
    assert set(listed) == {"items", "total", "page", "pageSize"}
    assert set(listed["items"][0]) == set(PUBLIC_FIELDS)
    meta = analyst.get(f"/api/reports/{created['reportId']}").json()
    assert set(meta) == set(PUBLIC_FIELDS) | {"versions"}
    assert set(meta["versions"][0]) == {
        "reportId",
        "version",
        "createdAt",
        "aiGenerated",
    }
    by_incident = analyst.get(f"/api/reports?incidentId={INC}").json()
    assert by_incident["total"] == 1


def test_creator_is_recorded_by_user_id(analyst: TestClient) -> None:
    from app.db.models import Report

    rid = str(make(analyst)["reportId"])
    with get_session_factory()() as s:
        row = s.get(Report, rid)
        assert row is not None and row.created_by_user_id is not None
        assert row.created_by_name == "Test Analyst"


def test_delete_succeeds_when_pdf_file_is_already_gone(
    analyst: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    rid = str(make(analyst)["reportId"])
    store = get_report_store(str(get_settings().reports_path))
    item = store.get(rid)
    assert item is not None
    pdf = store.pdf_path(item)
    assert pdf is not None
    pdf.unlink()
    assert analyst.get(f"/api/reports/{rid}/pdf").status_code == 404  # file hilang
    caplog.set_level("INFO", logger="idsylox.audit")
    url = f"/api/reports/{rid}"
    assert (
        analyst.delete(url, headers=ORIGIN).status_code == 403
    )  # tetap butuh password
    assert analyst.delete(url, headers={**ORIGIN, **CONFIRM_OK}).status_code == 204
    assert analyst.get(url).status_code == 404
    msgs = [r.getMessage() for r in caplog.records if r.name == "idsylox.audit"]
    assert any("outcome=ok" in m and rid in m for m in msgs)


def test_startup_imports_index_json_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "reports-import"
    root.mkdir()
    e = entry(1, incidentId="INC-7777", reportId="rpt-0000000000aa")
    (root / "index.json").write_text(json.dumps([e]), encoding="utf-8")
    monkeypatch.setenv("REPORTS_DIR", str(root))
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as c:
            r = c.post(
                "/api/auth/login",
                json={"email": ANALYST[0], "password": ANALYST[1], "remember": False},
                headers=ORIGIN,
            )
            assert r.status_code == 200
            got = c.get("/api/reports/rpt-0000000000aa")
            assert got.status_code == 200 and got.json()["incidentId"] == "INC-7777"
        assert not (root / "index.json").exists()
        assert (root / "index.json.imported").exists()
        with TestClient(create_app()) as c2:  # start ulang: tidak digandakan
            c2.post(
                "/api/auth/login",
                json={"email": ANALYST[0], "password": ANALYST[1], "remember": False},
                headers=ORIGIN,
            )
            assert c2.get("/api/reports?incidentId=INC-7777").json()["total"] == 1
        get_report_store(str(root)).clear()
    finally:
        get_settings.cache_clear()
