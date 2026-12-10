"""B4.4b: statistik dashboard dari agregat DB (bukan cache 5000) dan rencana query (EXPLAIN QUERY PLAN)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, text

from app.services import alert_query
from tests.b44_helpers import sf_of
from tests.b44b_helpers import CLASSES, SEVERITIES, STATUSES, seed_alerts
from tests.db_helpers import migrated_engine

N = 6200
Seeded = tuple[Engine, list[dict[str, Any]]]


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    e = migrated_engine(tmp_path_factory.mktemp("d") / "d.db")
    rows = seed_alerts(e, N)
    yield e, rows
    e.dispose()


def test_aggregates_match_manual_counts(seeded: Seeded) -> None:
    e, rows = seeded
    st = alert_query.alert_stats(sf_of(e))
    for cls in CLASSES:
        assert st["byClass"][cls] == sum(r["attack_class"] == cls for r in rows)
    for sev in SEVERITIES:
        assert st["bySeverity"][sev] == sum(r["severity"] == sev for r in rows)
    for s in STATUSES:
        assert st["byStatus"][s] == sum(r["status"] == s for r in rows)
    assert st["activeCritical"] == sum(
        r["severity"] == "critical" and r["status"] != "false_positive" for r in rows
    )
    assert sum(st["byClass"].values()) == N  # semua alert, bukan hanya 5000 terbaru


def test_top_ports_attackers_and_recent_match_manual(seeded: Seeded) -> None:
    e, rows = seeded
    st = alert_query.alert_stats(sf_of(e))
    ports: dict[int, int] = {}
    for r in rows:
        ports[r["dst_port"]] = ports.get(r["dst_port"], 0) + 1
    top = sorted(ports.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    assert [(p["port"], p["alerts"]) for p in st["topPorts"]] == top
    per_ip: dict[str, int] = {}
    for r in rows:
        per_ip[r["src_ip"]] = per_ip.get(r["src_ip"], 0) + 1
    assert st["topAttackers"][0]["alerts"] == max(per_ip.values())
    assert st["recent"][0]["id"] == f"alert-{N:04d}"
    assert len(st["recent"]) == 10
    assert alert_query.top_class_for(sf_of(e), st["topAttackers"][0]["ip"]) in CLASSES


def test_query_plans_use_indexes_not_full_scans(seeded: Seeded) -> None:
    e, _ = seeded
    base: dict[str, Any] = {
        "ip": None,
        "since_ms": None,
        "severity": None,
        "attack_class": None,
        "status": None,
        "search": None,
    }
    cases = {
        "list (timestamp desc)": alert_query.list_query([], "timestamp", "desc"),
        "status=new": alert_query.list_query(
            alert_query.filters(**{**base, "status": "new"}), "timestamp", "desc"
        ),
        "severity=high": alert_query.list_query(
            alert_query.filters(**{**base, "severity": "high"}), "timestamp", "desc"
        ),
        "class=DoS": alert_query.list_query(
            alert_query.filters(**{**base, "attack_class": "DoS"}), "timestamp", "desc"
        ),
    }
    with sf_of(e)() as s:
        for name, stmt in cases.items():
            sql = str(stmt.compile(compile_kwargs={"literal_binds": True}))
            plan = " | ".join(
                str(r[3]) for r in s.execute(text("EXPLAIN QUERY PLAN " + sql))
            )
            print(f"PLAN [{name}]: {plan}")
            assert "INDEX" in plan.upper(), (name, plan)  # SEARCH/SCAN ... USING INDEX
