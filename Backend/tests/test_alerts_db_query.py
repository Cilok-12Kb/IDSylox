"""B4.4b: /alerts dari DB: filter, sort, paginasi, total (termasuk > 5000 alert)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine

from app.services import alert_query
from tests.b44_helpers import sf_of
from tests.b44b_helpers import SEVERITIES, seed_alerts
from tests.db_helpers import migrated_engine

N = 6200  # > 5000 (batas cache memori)
Seeded = tuple[Engine, list[dict[str, Any]]]


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    e = migrated_engine(tmp_path_factory.mktemp("q") / "q.db")
    rows = seed_alerts(e, N)
    yield e, rows
    e.dispose()


def page(e: Engine, **kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "page": 1,
        "size": 20,
        "ip": None,
        "since_ms": None,
        "severity": None,
        "attack_class": None,
        "status": None,
        "search": None,
    }
    args.update(kw)
    return alert_query.page_alerts(sf_of(e), **args)


def test_total_and_pagination_beyond_the_5000_cache(seeded: Seeded) -> None:
    e, _ = seeded
    p1 = page(e, page=1, size=100)
    assert p1["total"] == N and len(p1["items"]) == 100
    assert p1["page"] == 1 and p1["pageSize"] == 100
    assert p1["items"][0]["id"] == f"alert-{N:04d}"  # terbaru dulu (timestamp desc)
    last = page(e, page=62, size=100)
    assert len(last["items"]) == 100 and last["items"][-1]["id"] == "alert-0001"
    assert page(e, page=63, size=100)["items"] == []  # lewat akhir
    ids = [a["id"] for pg in range(1, 63) for a in page(e, page=pg, size=100)["items"]]
    assert len(ids) == N and len(set(ids)) == N  # tanpa duplikat/terlewat


def test_json_shape_is_unchanged(seeded: Seeded) -> None:
    e, _ = seeded
    got = page(e, size=1)
    assert set(got) == {"items", "total", "page", "pageSize"}
    assert set(got["items"][0]) == {
        "id", "flowId", "timestamp", "srcIp", "dstIp", "srcPort", "dstPort",
        "protocol", "attackClass", "severity", "confidence", "status", "incidentId",
    }  # fmt: skip


def test_filters_match_manual_counts(seeded: Seeded) -> None:
    e, rows = seeded

    def manual(**c: Any) -> int:
        return sum(all(r[k] == v for k, v in c.items()) for r in rows)

    assert page(e, severity="critical")["total"] == manual(severity="critical")
    assert page(e, attack_class="Worms")["total"] == manual(attack_class="Worms")
    assert page(e, status="resolved")["total"] == manual(status="resolved")
    both = page(e, severity="high", attack_class="DoS", status="new")["total"]
    assert both == manual(severity="high", attack_class="DoS", status="new")
    ip = "192.168.56.113"
    assert page(e, ip=ip)["total"] == sum(
        ip in r["src_ip"] or ip in r["dst_ip"] for r in rows
    )
    assert page(e, ip="56.10")["total"] == N  # substring pada dstIp (192.168.56.102)


def test_search_matches_the_old_text_fields_case_insensitively(seeded: Seeded) -> None:
    e, rows = seeded
    assert page(e, search="ALERT-0042")["total"] == 1
    assert page(e, search="worms")["total"] == sum(
        r["attack_class"] == "Worms" for r in rows
    )

    def hay(r: dict[str, Any]) -> str:
        parts = [r["id"], r["src_ip"], r["dst_ip"], r["src_port"], r["dst_port"]]
        return " ".join(map(str, [*parts, r["attack_class"], r["protocol"]])).lower()

    assert page(e, search="1042")["total"] == sum("1042" in hay(r) for r in rows)
    assert page(e, search="%")["total"] == 0  # % dan _ diperlakukan literal
    assert page(e, search="a_b")["total"] == 0


def test_sort_orders_including_severity_rank(seeded: Seeded) -> None:
    e, _ = seeded
    sev = page(e, size=100, sort_by="severity", sort_dir="desc")["items"]
    ranks = [SEVERITIES.index(a["severity"]) for a in sev]
    assert ranks == sorted(ranks, reverse=True) and sev[0]["severity"] == "critical"
    asc = page(e, size=100, sort_by="severity", sort_dir="asc")["items"]
    assert asc[0]["severity"] == "low"
    conf = [a["confidence"] for a in page(e, size=100, sort_by="confidence")["items"]]
    assert conf == sorted(conf, reverse=True)
    by_cls = page(e, size=100, sort_by="attackClass", sort_dir="asc")["items"]
    names = [a["attackClass"] for a in by_cls]
    assert names == sorted(names)
    old_first = page(e, size=3, sort_by="timestamp", sort_dir="asc")["items"]
    assert [a["id"] for a in old_first] == ["alert-0001", "alert-0002", "alert-0003"]


def test_since_ms_filters_by_age(seeded: Seeded) -> None:
    e, _ = seeded
    assert (
        page(e, since_ms=1000)["total"] == 0
    )  # data bertanggal 2026-12-09, jauh sebelum sekarang
    assert page(e, since_ms=10**13)["total"] == N
