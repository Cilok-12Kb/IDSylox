"""Test autentikasi: login, password salah, proteksi endpoint, rate limit, logout."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.conftest import ANALYST, ORIGIN

PROTECTED = [
    "/api/auth/me",
    "/api/dashboard",
    "/api/flows",
    "/api/alerts",
    "/api/alerts/alert-0001",
    "/api/incidents",
    "/api/hosts",
    "/api/network/topology",
    "/api/model",
    "/api/settings",
    "/api/search?q=a",
    "/api/sensor/status",
    "/api/notifications",
]


def _login(
    c: TestClient, password: str, email: str = ANALYST[0], remember: bool = False
):
    return c.post(
        "/api/auth/login",
        json={"email": email, "password": password, "remember": remember},
        headers=ORIGIN,
    )


def test_health_open(anon: TestClient) -> None:
    r = anon.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_login_success_sets_httponly_cookie(anon: TestClient) -> None:
    r = _login(anon, ANALYST[1])
    assert r.status_code == 200
    assert set(r.json()) == {"id", "name", "email"}
    cookie = r.headers["set-cookie"].lower()
    assert (
        "httponly" in cookie
        and "samesite=strict" in cookie
        and "max-age=28800" in cookie
    )
    assert anon.get("/api/auth/me").json()["email"] == ANALYST[0]


def test_remember_lasts_7_days(anon: TestClient) -> None:
    r = _login(anon, ANALYST[1], remember=True)
    assert f"max-age={7 * 24 * 3600}" in r.headers["set-cookie"].lower()


def test_wrong_password_and_unknown_email_same_error(anon: TestClient) -> None:
    a = _login(anon, "salah-salah-salah")
    b = _login(anon, "salah-salah-salah", email="nobody@test.local")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "Invalid email or password"}


def test_rate_limit_login(anon: TestClient) -> None:
    codes = [_login(anon, "salah-salah-salah").status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5:] == [429, 429]
    assert "retry-after" in _login(anon, "salah-salah-salah").headers


def test_protected_endpoints_reject_without_cookie(anon: TestClient) -> None:
    for path in PROTECTED:
        assert anon.get(path).status_code == 401, path


def test_websocket_requires_session(anon: TestClient) -> None:
    # Handshake diterima lalu ditutup dengan 4401 (sesuai kontrak); tidak ada data yang dikirim.
    with (
        anon.websocket_connect("/api/ws/live", headers=ORIGIN) as ws,
        pytest.raises(WebSocketDisconnect) as exc,
    ):
        ws.receive_json()
    assert exc.value.code == 4401


def test_websocket_streams_live_update(
    analyst: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.routers.ws as ws_mod

    monkeypatch.setattr(ws_mod, "_delay", lambda: 0.01)
    with analyst.websocket_connect("/api/ws/live", headers=ORIGIN) as ws:
        msg = ws.receive_json()
    assert set(msg) == {"flow", "alert", "data"} and "kpis" in msg["data"]


def test_logout_is_idempotent_without_session(anon: TestClient) -> None:
    assert anon.post("/api/auth/logout", headers=ORIGIN).status_code == 204


def test_logout_clears_session(analyst: TestClient) -> None:
    assert analyst.post("/api/auth/logout", headers=ORIGIN).status_code == 204
    assert analyst.get("/api/auth/me").status_code == 401
