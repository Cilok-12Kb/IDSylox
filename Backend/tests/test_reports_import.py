"""B4.1: impor index.json -> tabel reports (idempoten, entri rusak dilewati, PDF tidak dipindah)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine

from app.reports.importer import import_reports_index
from app.reports.store import ReportStore
from tests.db_helpers import migrated_engine
from tests.reports_db_helpers import count, entry, sf_of, write_index

Env = tuple[Engine, Path, ReportStore]


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    engine = migrated_engine(tmp_path / "t.db")
    root = tmp_path / "reports"
    root.mkdir()
    yield engine, root, ReportStore(root, sf_of(engine))
    engine.dispose()


def test_import_is_idempotent_and_renames_index(env: Env) -> None:
    engine, root, store = env
    (root / entry(1)["file"]).write_bytes(b"%PDF-1")
    index = write_index(root, [entry(1), entry(2)])
    original = index.read_bytes()

    r1 = import_reports_index(sf_of(engine), root)
    assert (r1.imported, r1.skipped_existing, r1.skipped_invalid) == (2, 0, 0)
    assert r1.missing_pdf == 1  # PDF v2 tidak ada: tetap diimpor
    assert not index.exists()
    assert (root / "index.json.imported").read_bytes() == original
    assert count(engine) == 2

    r2 = import_reports_index(sf_of(engine), root)  # tanpa index.json: no-op
    assert (r2.found, r2.imported) == (False, 0) and count(engine) == 2

    write_index(root, [entry(1), entry(2)])  # index lama muncul lagi
    r3 = import_reports_index(sf_of(engine), root)
    assert (r3.imported, r3.skipped_existing) == (0, 2) and count(engine) == 2
    assert (
        root / "index.json.imported"
    ).read_bytes() == original  # arsip tidak ditimpa
    assert len(list(root.glob("index.json.imported*"))) == 2
    assert [i["version"] for i in store.list()] == [2, 1]


def test_import_keeps_public_json_and_does_not_move_pdfs(env: Env) -> None:
    engine, root, store = env
    e = entry(1)
    pdf = root / e["file"]
    pdf.write_bytes(b"%PDF-1")
    write_index(root, [e])
    import_reports_index(sf_of(engine), root)
    assert pdf.read_bytes() == b"%PDF-1"  # tidak dipindah/diubah
    got = store.get(e["reportId"])
    assert got is not None and got["file"] == e["file"]
    public = ReportStore.public(got)
    assert public == {k: e[k] for k in public}  # identik dengan entri index.json
    assert store.pdf_path(got) == pdf.resolve()


def test_corrupt_entries_are_skipped_with_warning(
    env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    engine, root, _ = env
    bad: list[object] = [
        entry(3, reportId="rpt-../x"),
        entry(4, file="../../etc/passwd"),
        entry(5, version="x"),
        entry(6, sha256="zz"),
        entry(7, language="fr"),
        entry(8, createdAt="bukan tanggal"),
        entry(9, aiGenerated="ya"),
        entry(2, incidentId=None),
        "bukan objek",
        42,
    ]
    write_index(root, [entry(1), *bad])
    caplog.set_level("WARNING", logger="idsylox.reports.import")
    r = import_reports_index(sf_of(engine), root)
    assert (r.imported, r.skipped_invalid) == (1, len(bad))
    assert count(engine) == 1
    assert sum("dilewati" in m for m in caplog.messages) == len(bad)
    assert (root / "index.json.imported").exists()


def test_unreadable_index_is_left_alone(env: Env) -> None:
    engine, root, _ = env
    (root / "index.json").write_text("{bukan json", encoding="utf-8")
    r = import_reports_index(sf_of(engine), root)
    assert r.found and r.imported == 0 and (root / "index.json").exists()
    (root / "index.json").write_text('{"a": 1}', encoding="utf-8")  # bukan daftar
    import_reports_index(sf_of(engine), root)
    assert (root / "index.json").exists() and count(engine) == 0


def test_conflicting_version_is_skipped_not_duplicated(env: Env) -> None:
    engine, root, _ = env
    write_index(root, [entry(1), entry(2, version=1)])  # (INC-0001, v1) bentrok
    r = import_reports_index(sf_of(engine), root)
    assert (r.imported, r.skipped_existing) == (1, 1) and count(engine) == 1
