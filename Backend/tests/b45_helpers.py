"""Helper test B4.5: DB sementara dengan alert, laporan lama (soft ref), pembuatan insiden."""

from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy import Engine, text

from app.services.alert_repo import AlertRepo
from app.services.alert_writer import AlertWriter
from app.services.incident_repo import IncidentRepo
from tests.b44_helpers import make_record, sf_of

REPORT = (
    "INSERT INTO reports (report_id,incident_id,alert_id,version,created_at,created_by_name,ai_generated,"
    "severity,predicted_class,language,sha256,size_bytes,file_name) VALUES "
    "(:r,:i,:a,1,'2026-12-01','x',0,'high','DoS','en','a',1,:f)"
)
USER = (
    "INSERT INTO users (id,email,name,password_hash,created_at) "
    "VALUES (:i,:e,'U','h','2026-01-01')"
)


def add_users(engine: Engine) -> None:
    with engine.begin() as c:
        c.execute(text(USER), {"i": "u1", "e": "a@x.co"})
        c.execute(text(USER), {"i": "u2", "e": "b@x.co"})


def seed_alerts(engine: Engine, n: int) -> None:
    async def go() -> None:
        w = AlertWriter(session_factory=sf_of(engine), batch_size=1000, interval=0.01)
        w.start()
        for k in range(1, n + 1):
            await w.put(make_record(k))
        await w.stop()

    asyncio.run(go())


def api_alert(engine: Engine, aid: str) -> dict[str, Any]:
    got = AlertRepo(sf_of(engine)).get_alert(aid)
    assert got is not None
    return got


def old_report(
    engine: Engine, incident: str, n: int = 1, alert: str | None = None
) -> None:
    with engine.begin() as c:
        c.execute(
            text(REPORT),
            {
                "r": f"rpt-{n:012x}",
                "i": incident,
                "a": alert,
                "f": f"{incident}_v1_2026120100000{n}.pdf",
            },
        )


def create(
    repo: IncidentRepo, engine: Engine, aid: str, user: str | None = "u1"
) -> tuple[dict[str, Any], bool]:
    return repo.create_ai_report(
        api_alert(engine, aid),
        [{"id": "T1190", "name": "x"}],
        "# laporan",
        None,
        {"fallback": True},
        user,
    )
