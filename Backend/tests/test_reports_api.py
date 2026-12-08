"""API laporan: buat versi, daftar/filter, metadata, PDF (header keamanan), hapus (admin), anti path traversal."""
from __future__ import annotations

import hashlib
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.reports.store import FILE_NAME, REPORT_ID, safe_incident_id
from tests.conftest import ORIGIN

INC = "INC-0001"


def make(c: TestClient, lang: str = "en", incident: str = INC) -> Any:
    return c.post(f"/api/incidents/{incident}/reports", json={"language": lang}, headers=ORIGIN)


def test_requires_login(anon: TestClient) -> None:
    assert make(anon).status_code == 401
    for path in ("/api/reports", "/api/reports/rpt-aaaaaaaaaaaa", "/api/reports/rpt-aaaaaaaaaaaa/pdf"):
        assert anon.get(path).status_code == 401
    assert anon.delete("/api/reports/rpt-aaaaaaaaaaaa", headers=ORIGIN).status_code == 401


def test_create_template_report_and_versions_increase(analyst: TestClient) -> None:
    r1, r2 = make(analyst), make(analyst, "id")
    assert r1.status_code == r2.status_code == 201
    a, b = r1.json(), r2.json()
    assert (a["version"], b["version"]) == (1, 2) and a["incidentId"] == INC and REPORT_ID.match(a["reportId"])
    assert a["aiGenerated"] is False and a["fallbackReason"] == "disabled" and a["language"] == "en"
    assert b["language"] == "id" and a["reportId"] != b["reportId"]
    assert make(analyst, incident="INC-9999").status_code == 404
    assert analyst.post(f"/api/incidents/{INC}/reports", json={"language": "xx"}, headers=ORIGIN).status_code == 422


def test_metadata_sha256_equals_file_hash_and_headers(analyst: TestClient) -> None:
    meta = make(analyst).json()
    got = analyst.get(f"/api/reports/{meta['reportId']}/pdf")
    assert got.status_code == 200 and got.headers["content-type"] == "application/pdf"
    assert got.content[:5] == b"%PDF-" and hashlib.sha256(got.content).hexdigest() == meta["sha256"]
    assert meta["sizeBytes"] == len(got.content)
    assert got.headers["x-content-type-options"] == "nosniff" and got.headers["cache-control"] == "private, no-store"
    assert got.headers["content-disposition"].startswith("inline;")
    found = re.search(r'filename="([^"]+)"', got.headers["content-disposition"])
    assert found is not None and FILE_NAME.match(found.group(1)) and found.group(1).startswith(f"{INC}_v1_")
    dl = analyst.get(f"/api/reports/{meta['reportId']}/pdf?download=1")
    assert dl.headers["content-disposition"].startswith("attachment;")
    info = analyst.get(f"/api/reports/{meta['reportId']}").json()
    assert info["sha256"] == meta["sha256"] and [v["version"] for v in info["versions"]] == [1]


def test_list_filters_and_pagination(analyst: TestClient) -> None:
    for _ in range(3):
        make(analyst)
    items = analyst.get("/api/reports?pageSize=2").json()
    assert items["total"] == 3 and len(items["items"]) == 2 and items["pageSize"] == 2
    assert analyst.get("/api/reports?aiGenerated=true").json()["total"] == 0
    assert analyst.get("/api/reports?aiGenerated=false").json()["total"] == 3
    assert analyst.get("/api/reports?class=NoSuchClass").json()["total"] == 0
    assert analyst.get(f"/api/reports?search={INC}").json()["total"] == 3
    assert analyst.get("/api/reports?pageSize=101").status_code == 422


def test_only_admin_can_delete_and_other_versions_remain(analyst: TestClient, admin: TestClient) -> None:
    a, b = make(analyst).json(), make(analyst).json()
    assert analyst.delete(f"/api/reports/{a['reportId']}", headers=ORIGIN).status_code == 403
    assert admin.delete(f"/api/reports/{a['reportId']}", headers=ORIGIN).status_code == 204
    assert analyst.get(f"/api/reports/{a['reportId']}").status_code == 404
    assert analyst.get(f"/api/reports/{b['reportId']}/pdf").status_code == 200  # versi lain tetap
    assert admin.delete(f"/api/reports/{a['reportId']}", headers=ORIGIN).status_code == 404


@pytest.mark.parametrize("bad", ["..%2F..%2Fsecret", "rpt-../x", "rpt-zzzzzzzzzzzz", "x", "RPT-AAAAAAAAAAAA"])
def test_report_id_cannot_traverse_paths(analyst: TestClient, bad: str) -> None:
    assert analyst.get(f"/api/reports/{bad}/pdf").status_code == 404
    assert analyst.get(f"/api/reports/{bad}").status_code == 404


def test_filename_is_server_side_only(analyst: TestClient) -> None:
    assert safe_incident_id("../../etc/passwd") == "etcpasswd" and safe_incident_id("INC-0002") == "INC-0002"
    assert safe_incident_id("....") == "INC" and len(safe_incident_id("A" * 99)) == 32
    assert "file" not in make(analyst).json()  # nama file internal tidak diekspos
